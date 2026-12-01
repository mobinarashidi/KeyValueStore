from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from adapters.outbound.memory.in_memory_record_repository import InMemoryRecordRepository
from adapters.outbound.caching.lru_record_repository import LruRecordRepository
from adapters.outbound.sqlite.database import Database
from adapters.outbound.sqlite.sqlite_api_key_repository import SqliteApiKeyRepository
from adapters.outbound.sqlite.sqlite_record_repository import SqliteRecordRepository
from application.errors import Unauthorized
from application.use_cases.api_keys.authorize import AuthorizeUseCase
from application.api_key_digest import digest_key
from application.use_cases.api_keys.manage_api_keys import ManageApiKeysUseCase
from application.use_cases.records import DeleteUseCase, GetUseCase, PutUseCase
from domain.api_key import ApiKey, Principal, Role
from domain.record import Record


class SqlitePersistenceTests(TestCase):
    def setUp(self) -> None:
        self.admin = Principal("admin", Role.ADMIN, frozenset())
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "store.sqlite3"
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def clock(self) -> datetime:
        return self.now

    def test_records_and_expiration_survive_reopening_database(self) -> None:
        records = SqliteRecordRepository(Database(self.path))
        put = PutUseCase(records, self.clock)
        put.execute("first", "settings", {"theme": "dark"}, {"source": "demo"}, ttl_seconds=2, principal=self.admin)
        put.execute("second", "settings", None, principal=self.admin)
        put.execute("second", "settings", ["light"], principal=self.admin)

        records = SqliteRecordRepository(Database(self.path))
        get = GetUseCase(records, self.clock)
        result = get.execute("first", "settings", principal=self.admin)
        self.assertEqual(result.value, {"theme": "dark"})
        self.assertEqual(result.metadata, {"source": "demo"})
        self.assertEqual(result.expires_at, self.now + timedelta(seconds=2))
        self.now += timedelta(seconds=2)
        self.assertIsNone(get.execute("first", "settings", principal=self.admin))
        self.assertEqual(get.execute("second", "settings", principal=self.admin).value, ["light"])

        delete = DeleteUseCase(records)
        self.assertTrue(delete.execute("second", "settings", principal=self.admin))
        self.assertFalse(delete.execute("second", "settings", principal=self.admin))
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

    def test_purge_removes_expired_records_and_preserves_live_records(self) -> None:
        for repository in (InMemoryRecordRepository(), SqliteRecordRepository(Database(self.path))):
            with self.subTest(repository=type(repository).__name__):
                cache = LruRecordRepository(repository, self.clock, capacity=2)
                cache.put(Record("demo", "expired", "old", expires_at=self.now + timedelta(microseconds=1)))
                cache.put(Record("demo", "live", "new"))
                self.assertEqual(cache.purge_expired(self.now), 0)
                self.now += timedelta(microseconds=1)
                self.assertEqual(cache.purge_expired(self.now), 1)
                self.assertIsNone(cache.get("demo", "expired"))
                self.assertIsNone(repository.get("demo", "expired"))
                self.assertEqual(cache.get("demo", "live").value, "new")

    def test_cache_eviction_keeps_sqlite_record(self) -> None:
        repository = SqliteRecordRepository(Database(self.path))
        cache = LruRecordRepository(repository, self.clock, capacity=1)
        first = Record("demo", "first", "dark")
        cache.put(first)
        cache.put(Record("demo", "second", "light"))
        self.assertEqual(repository.get("demo", "first"), first)
        self.assertEqual(cache.get("demo", "first"), first)

    def test_list_keys_contract_matches_memory_and_sqlite(self) -> None:
        memory = InMemoryRecordRepository()
        sqlite = SqliteRecordRepository(Database(self.path))
        keys = ("", "a", "a%", "a_", "ab", "b", "é", "😀", "😀x", "\U0010ffff", "\U0010ffffx")
        for repository in (memory, sqlite):
            for key in keys:
                repository.put(Record("one", key, True, expires_at=self.now if key == "ab" else None))
            repository.put(Record("two", "a", True))
        for prefix in ("", "a", "a%", "a_", "ab", "é", "😀", "\U0010ffff", "missing"):
            for limit in (1, 3, 100):
                with self.subTest(prefix=prefix, limit=limit):
                    expected = sorted(key for key in keys if key != "ab" and key.startswith(prefix))[:limit]
                    self.assertEqual(memory.list_keys("one", prefix, limit, self.now), expected)
                    self.assertEqual(sqlite.list_keys("one", prefix, limit, self.now), expected)
