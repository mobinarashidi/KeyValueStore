import asyncio
from contextlib import asynccontextmanager, suppress
import logging
from datetime import datetime, timezone
from os import getenv
from pathlib import Path

from fastapi import FastAPI

from adapters.inbound.http.api_key_routes import create_api_key_router
from adapters.inbound.http.record_routes import create_record_router
from adapters.outbound.memory.in_memory_api_key_repository import InMemoryApiKeyRepository
from adapters.outbound.memory.in_memory_record_repository import InMemoryRecordRepository
from adapters.outbound.caching.lru_record_repository import LruRecordRepository
from adapters.outbound.sqlite.database import Database
from adapters.outbound.sqlite.sqlite_api_key_repository import SqliteApiKeyRepository
from adapters.outbound.sqlite.sqlite_record_repository import SqliteRecordRepository
from application.ports.api_key_repository import ApiKeyRepository
from application.ports.record_repository import RecordRepository
from application.use_cases.records import DeleteUseCase, GetUseCase, ListKeysUseCase, PutUseCase
from application.use_cases.api_keys.authorize import AuthorizeUseCase
from application.api_key_digest import digest_key
from application.use_cases.api_keys.manage_api_keys import ManageApiKeysUseCase
from domain.api_key import ApiKey, Principal, Role


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_repositories() -> tuple[RecordRepository, ApiKeyRepository]:
    backend = getenv("STORE_BACKEND", "memory")
    bootstrap_secret = getenv("BOOTSTRAP_API_KEY")
    bootstrap_key = None
    if bootstrap_secret:
        admin = Principal("bootstrap", Role.ADMIN, frozenset())
        bootstrap_key = ApiKey("bootstrap", digest_key(bootstrap_secret), admin)

    if backend == "memory":
        if bootstrap_key is None:
            logging.getLogger(__name__).warning("No administrator configured. Set BOOTSTRAP_API_KEY.")
        keys = InMemoryApiKeyRepository()
        if bootstrap_key is not None:
            keys.add(bootstrap_key)
        return InMemoryRecordRepository(), keys

    if backend == "sqlite":
        try:
            capacity = int(getenv("CACHE_CAPACITY", "128"))
        except ValueError as error:
            raise ValueError("CACHE_CAPACITY must be a non-negative integer") from error
        if capacity < 0:
            raise ValueError("CACHE_CAPACITY must be a non-negative integer")

        database = Database(Path(getenv("SQLITE_PATH", "key-value-store.sqlite3")).resolve())
        sqlite_keys = SqliteApiKeyRepository(database)
        if bootstrap_key is not None:
            sqlite_keys.seed_bootstrap(bootstrap_key)
        if not sqlite_keys.has_active_admin():
            logging.getLogger(__name__).warning("SQLite store has no active administrator.")
        records = SqliteRecordRepository(database)
        if capacity == 0:
            return records, sqlite_keys
        return LruRecordRepository(records, utc_now, capacity), sqlite_keys

    raise ValueError(f"Unknown STORE_BACKEND {backend!r}; expected memory or sqlite")


def create_app() -> FastAPI:
    records, keys = create_repositories()
    authorize = AuthorizeUseCase(keys)
    async def purge_expired_records() -> None:
        while True:
            try:
                await asyncio.to_thread(records.purge_expired, utc_now())
            except Exception:
                logging.getLogger(__name__).exception("Could not purge expired records")
            await asyncio.sleep(60)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        cleanup = asyncio.create_task(purge_expired_records())
        try:
            yield
        finally:
            cleanup.cancel()
            with suppress(asyncio.CancelledError):
                await cleanup

    app = FastAPI(title="Key-Value Store", lifespan=lifespan)
    app.include_router(
        create_record_router(
            PutUseCase(records, utc_now), GetUseCase(records, utc_now), DeleteUseCase(records), authorize, ListKeysUseCase(records, utc_now)
        )
    )
    app.include_router(create_api_key_router(ManageApiKeysUseCase(keys, authorize)))
    return app


app = create_app()
