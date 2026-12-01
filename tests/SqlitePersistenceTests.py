from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from Adapters.Outbound.Sqlite.Database import Database
from Adapters.Outbound.Sqlite.SqliteApiKeyRepository import SqliteApiKeyRepository
from Adapters.Outbound.Sqlite.SqliteRecordRepository import SqliteRecordRepository
from Application.UseCases.ApiKeys.AuthorizeUseCase import AuthorizeUseCase, Unauthorized, digest_key
from Application.UseCases.ApiKeys.ManageApiKeysUseCase import ManageApiKeysUseCase
from Application.UseCases.Records import DeleteUseCase, GetUseCase, PutUseCase
from Domain.ApiKey import ApiKey, Principal, Role


class SqlitePersistenceTests(TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "store.sqlite3"
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def clock(self) -> datetime:
        return self.now

    def test_records_and_expiration_survive_reopening_database(self) -> None:
        records = SqliteRecordRepository(Database(self.path))
        put = PutUseCase(records, self.clock)
        put.execute("first", "settings", {"theme": "dark"}, {"source": "demo"}, ttl_seconds=2)
        put.execute("second", "settings", None)
        put.execute("second", "settings", ["light"])

        records = SqliteRecordRepository(Database(self.path))
        get = GetUseCase(records, self.clock)
        result = get.execute("first", "settings")
        self.assertEqual(result.value, {"theme": "dark"})
        self.assertEqual(result.metadata, {"source": "demo"})
        self.assertEqual(result.expires_at, self.now + timedelta(seconds=2))
        self.now += timedelta(seconds=2)
        self.assertIsNone(get.execute("first", "settings"))
        self.assertEqual(get.execute("second", "settings").value, ["light"])

        delete = DeleteUseCase(records)
        self.assertTrue(delete.execute("second", "settings"))
        self.assertFalse(delete.execute("second", "settings"))
        self.assertIsNone(SqliteRecordRepository(Database(self.path)).get("second", "settings"))

    def test_key_rotation_and_revocation_survive_reopening_database(self) -> None:
        keys = SqliteApiKeyRepository(Database(self.path))
        admin_secret = "test-bootstrap-secret"
        bootstrap = ApiKey("bootstrap", digest_key(admin_secret), Principal("admin", Role.ADMIN, frozenset()))
        keys.seed_bootstrap(bootstrap)
        manage = ManageApiKeysUseCase(keys, AuthorizeUseCase(keys))
        principal = Principal("alice", Role.WRITER, frozenset({"first", "second"}))
        original = manage.issue(admin_secret, principal)
        revoked = manage.issue(admin_secret, principal)
        rotated = manage.rotate(admin_secret, original.key_id)
        manage.revoke(admin_secret, revoked.key_id)
        rotated_bootstrap = manage.rotate(admin_secret, bootstrap.key_id)

        keys = SqliteApiKeyRepository(Database(self.path))
        keys.seed_bootstrap(bootstrap)
        authorize = AuthorizeUseCase(keys)
        self.assertEqual(authorize.execute(rotated.api_key, "first", write=True), principal)
        for secret in (original.api_key, revoked.api_key, admin_secret):
            with self.subTest(secret=secret), self.assertRaises(Unauthorized):
                authorize.execute(secret, "first")

        manage = ManageApiKeysUseCase(keys, authorize)
        manage.revoke(rotated_bootstrap.api_key, bootstrap.key_id)
        keys = SqliteApiKeyRepository(Database(self.path))
        keys.seed_bootstrap(bootstrap)
        with self.assertRaises(Unauthorized):
            AuthorizeUseCase(keys).execute(admin_secret)
