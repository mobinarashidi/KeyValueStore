from datetime import datetime, timezone
import json
from unittest import IsolatedAsyncioTestCase

from fastapi import FastAPI

from adapters.inbound.http.record_routes import create_record_router
from adapters.outbound.memory.in_memory_api_key_repository import InMemoryApiKeyRepository
from adapters.outbound.memory.in_memory_record_repository import InMemoryRecordRepository
from application.api_key_digest import digest_key
from application.use_cases.api_keys.authorize import AuthorizeUseCase
from application.use_cases.records import DeleteUseCase, GetUseCase, ListKeysUseCase, PutUseCase
from domain.api_key import ApiKey, Principal, Role


class RecordHttpTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        keys = InMemoryApiKeyRepository()
        for role in (Role.READER, Role.WRITER):
            keys.add(ApiKey(role.value, digest_key(role.value), Principal(role.value, role, frozenset({"demo"}))))
        records = InMemoryRecordRepository()

        def clock() -> datetime:
            return datetime.now(timezone.utc)

        self.app = FastAPI()
        self.app.include_router(
            create_record_router(
                PutUseCase(records, clock), GetUseCase(records, clock), DeleteUseCase(records), AuthorizeUseCase(keys), ListKeysUseCase(records, clock)
            )
        )

    async def request(self, method: str, secret: str | None = None, payload: dict | None = None, *,
        path: str = "/namespaces/demo/records/theme/dark",
        query: bytes = b"",
    ) -> int:
        headers = [(b"content-type", b"application/json")]
        if secret is not None:
            headers.append((b"x-api-key", secret.encode()))
        messages = []

        async def receive():
            return {"type": "http.request", "body": json.dumps(payload).encode() if payload is not None else b""}

        async def send(message):
            messages.append(message)

        await self.app(
            {
                "type": "http",
                "method": method,
                "path": path,
                "query_string": query,
                "headers": headers,
                "scheme": "http",
                "http_version": "1.1",
            },
            receive,
            send,
        )
        self.response_body = b"".join(message["body"] for message in messages if message["type"] == "http.response.body")
        return messages[0]["status"]

    async def test_authentication_permissions_validation_and_path_keys(self) -> None:
        self.assertEqual(await self.request("GET"), 401)
        self.assertEqual(await self.request("PUT", "reader", {"value": "dark"}), 403)
        self.assertEqual(await self.request("PUT", "writer", {"value": "dark", "ttl_seconds": 0}), 422)
        self.assertEqual(await self.request("PUT", "writer", {"value": "dark"}), 204)
        self.assertEqual(await self.request("GET", "reader"), 200)
        self.assertEqual(await self.request("DELETE", "reader"), 403)
        self.assertEqual(await self.request("DELETE", "writer"), 204)
        self.assertEqual(await self.request("GET", "writer"), 404)

    async def test_list_keys_route(self) -> None:
        self.assertEqual(await self.request("PUT", "writer", {"value": True}), 204)
        path = "/namespaces/demo/keys"
        self.assertEqual(await self.request("GET", "reader", path=path, query=b"prefix=theme%2F&limit=1"), 200)
        self.assertEqual(json.loads(self.response_body), ["theme/dark"])
        self.assertEqual(await self.request("GET", "reader", path=path, query=b"limit=0"), 422)
        self.assertEqual(await self.request("GET", "reader", path="/namespaces/other/keys"), 403)
        self.assertEqual(await self.request("GET", path=path), 401)
