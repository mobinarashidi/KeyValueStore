from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from Adapters.Outbound.LruRecordRepository import LruRecordRepository
from Adapters.Outbound.Sqlite.Database import Database
from Adapters.Outbound.Sqlite.SqliteRecordRepository import SqliteRecordRepository
from Domain.Record import Record


class LruRecordRepositoryTests(TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.storage = SqliteRecordRepository(Database(Path(directory.name) / "store.sqlite3"))
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.cache = LruRecordRepository(self.storage, lambda: self.now, capacity=2)

    def test_read_refreshes_recency_and_evicted_record_remains_in_sqlite(self) -> None:
        first = Record("first", "theme", "dark")
        second = Record("second", "theme", "light")
        self.cache.put(first)
        self.cache.put(second)

        with patch.object(self.storage, "get", wraps=self.storage.get) as read:
            self.assertEqual(self.cache.get("first", "theme"), first)
            self.cache.put(Record("third", "theme", "blue"))
            self.assertEqual(self.cache.get("first", "theme"), first)
            read.assert_not_called()
            self.assertEqual(self.cache.get("second", "theme"), second)
            self.assertEqual(self.cache.get("second", "theme"), second)
            read.assert_called_once_with("second", "theme")

    def test_expired_record_is_hidden_on_cache_hits_and_misses(self) -> None:
        record = Record("first", "theme", "dark", expires_at=self.now + timedelta(seconds=2))
        self.cache.put(record)
        self.assertEqual(self.cache.get("first", "theme"), record)
        self.now = record.expires_at
        self.assertIsNone(self.cache.get("first", "theme"))
        self.assertIsNone(self.cache.get("first", "theme"))
        self.assertEqual(self.storage.get("first", "theme"), record)

    def test_update_and_delete_are_reflected_in_cache_and_storage(self) -> None:
        self.cache.put(Record("first", "theme", "dark"))
        updated = Record("first", "theme", {"mode": "light"})
        self.cache.put(updated)
        result = self.cache.get("first", "theme")
        result.value["mode"] = "changed"
        self.assertEqual(self.cache.get("first", "theme"), updated)
        self.assertEqual(self.storage.get("first", "theme"), updated)
        self.assertTrue(self.cache.delete("first", "theme"))
        self.assertIsNone(self.cache.get("first", "theme"))
        self.assertIsNone(self.storage.get("first", "theme"))

    def test_failed_write_or_delete_does_not_change_cached_value(self) -> None:
        record = Record("first", "theme", "dark")
        self.cache.put(record)

        with patch.object(self.storage, "put", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.cache.put(Record("first", "theme", "light"))
        with patch.object(self.storage, "delete", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.cache.delete("first", "theme")

        self.assertEqual(self.cache.get("first", "theme"), record)
