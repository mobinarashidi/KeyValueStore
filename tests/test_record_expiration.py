from datetime import datetime, timedelta, timezone
from unittest import TestCase

from adapters.outbound.memory.in_memory_record_repository import InMemoryRecordRepository
from application.errors import Forbidden
from application.use_cases.records import DeleteUseCase, GetUseCase, InvalidTTL, ListKeysUseCase, PutUseCase
from domain.api_key import Principal, Role


class RecordTTLTests(TestCase):
    def setUp(self) -> None:
        self.admin = Principal("admin", Role.ADMIN, frozenset())
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        repository = InMemoryRecordRepository()
        self.put = PutUseCase(repository, self.clock)
        self.get = GetUseCase(repository, self.clock)
        self.delete = DeleteUseCase(repository)
        self.list_keys = ListKeysUseCase(repository, self.clock)

    def clock(self) -> datetime:
        return self.now

    def test_expiration_boundary_and_namespace_isolation(self) -> None:
        self.put.execute("first", "theme", "dark", {"source": "demo"}, ttl_seconds=2, principal=self.admin)
        self.put.execute("second", "theme", "light", principal=self.admin)
        expires_at = self.now + timedelta(seconds=2)
        self.now = expires_at - timedelta(microseconds=1)
        record = self.get.execute("first", "theme", principal=self.admin)
        self.assertEqual(record.expires_at, expires_at)
        self.assertEqual(record.metadata, {"source": "demo"})

        self.now = expires_at
        self.assertIsNone(self.get.execute("first", "theme", principal=self.admin))
        self.assertEqual(self.get.execute("second", "theme", principal=self.admin).value, "light")

    def test_replacing_record_without_ttl_clears_expiration(self) -> None:
        self.put.execute("first", "theme", "dark", ttl_seconds=1, principal=self.admin)
        self.put.execute("first", "theme", "light", principal=self.admin)
        self.now += timedelta(seconds=1)

        record = self.get.execute("first", "theme", principal=self.admin)
        self.assertIsNone(record.expires_at)
        self.assertEqual(record.value, "light")

    def test_invalid_ttl_keeps_existing_record(self) -> None:
        self.put.execute("first", "theme", "dark", principal=self.admin)
        for ttl in (0, -1, True, 1.5, "2", 10**30):
            with self.subTest(ttl=ttl), self.assertRaises(InvalidTTL):
                self.put.execute("first", "theme", "light", ttl_seconds=ttl, principal=self.admin)

        self.assertEqual(self.get.execute("first", "theme", principal=self.admin).value, "dark")

    def test_namespace_permissions_and_delete_with_memory(self) -> None:
        reader = Principal("reader", Role.READER, frozenset({"first"}))
        writer = Principal("writer", Role.WRITER, frozenset({"first"}))
        self.put.execute("first", "theme", "dark", principal=writer)
        self.put.execute("second", "theme", "light", principal=self.admin)
        self.assertEqual(self.get.execute("first", "theme", principal=reader).value, "dark")
        with self.assertRaises(Forbidden):
            self.put.execute("first", "theme", "light", principal=reader)
        with self.assertRaises(Forbidden):
            self.delete.execute("first", "theme", principal=reader)
        with self.assertRaises(Forbidden):
            self.get.execute("second", "theme", principal=writer)
        self.assertTrue(self.delete.execute("first", "theme", principal=writer))
        self.assertFalse(self.delete.execute("first", "theme", principal=writer))
        self.assertEqual(self.get.execute("second", "theme", principal=self.admin).value, "light")

    def test_list_keys_orders_filters_and_limits_live_records(self) -> None:
        for key in ("theme/z", "theme/a", "other"):
            self.put.execute("first", key, True, principal=self.admin)
        self.put.execute("first", "theme/0", True, ttl_seconds=1, principal=self.admin)
        self.put.execute("second", "theme/1", True, principal=self.admin)
        self.now += timedelta(seconds=1)
        self.assertEqual(self.list_keys.execute("first", "theme/", 1, principal=self.admin), ["theme/a"])
        self.assertEqual(
            self.list_keys.execute("first", "theme/", principal=self.admin), ["theme/a", "theme/z"]
        )

    def test_list_keys_requires_namespace_permission(self) -> None:
        reader = Principal("reader", Role.READER, frozenset({"first"}))
        self.assertEqual(self.list_keys.execute("first", principal=reader), [])
        with self.assertRaises(Forbidden):
            self.list_keys.execute("second", principal=reader)
