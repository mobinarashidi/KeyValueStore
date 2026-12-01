from datetime import datetime, timedelta, timezone
from unittest import TestCase

from Adapters.Outbound.InMemoryRecordRepository import InMemoryRecordRepository
from Application.UseCases.Records import GetUseCase, InvalidTTL, PutUseCase


class RecordTTLTests(TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        repository = InMemoryRecordRepository()
        self.put = PutUseCase(repository, self.clock)
        self.get = GetUseCase(repository, self.clock)

    def clock(self) -> datetime:
        return self.now

    def test_expiration_boundary_and_namespace_isolation(self) -> None:
        self.put.execute("first", "theme", "dark", {"source": "demo"}, ttl_seconds=2)
        self.put.execute("second", "theme", "light")
        expires_at = self.now + timedelta(seconds=2)
        self.now = expires_at - timedelta(microseconds=1)
        record = self.get.execute("first", "theme")
        self.assertEqual(record.expires_at, expires_at)
        self.assertEqual(record.metadata, {"source": "demo"})

        self.now = expires_at
        self.assertIsNone(self.get.execute("first", "theme"))
        self.assertEqual(self.get.execute("second", "theme").value, "light")

    def test_replacing_record_without_ttl_clears_expiration(self) -> None:
        self.put.execute("first", "theme", "dark", ttl_seconds=1)
        self.put.execute("first", "theme", "light")
        self.now += timedelta(seconds=1)

        record = self.get.execute("first", "theme")
        self.assertIsNone(record.expires_at)
        self.assertEqual(record.value, "light")

    def test_invalid_ttl_keeps_existing_record(self) -> None:
        self.put.execute("first", "theme", "dark")
        for ttl in (0, -1, True, 1.5, "2", 10**30):
            with self.subTest(ttl=ttl), self.assertRaises(InvalidTTL):
                self.put.execute("first", "theme", "light", ttl_seconds=ttl)

        self.assertEqual(self.get.execute("first", "theme").value, "dark")
