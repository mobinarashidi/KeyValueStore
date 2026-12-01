from copy import deepcopy
from datetime import datetime
from threading import Lock

from domain.record import Record


class InMemoryRecordRepository:
    def __init__(self) -> None:
        self._lock = Lock()
        self._records: dict[tuple[str, str], Record] = {}

    def put(self, record: Record) -> None:
        with self._lock:
            self._records[record.namespace, record.key] = deepcopy(record)

    def get(self, namespace: str, key: str) -> Record | None:
        with self._lock:
            return deepcopy(self._records.get((namespace, key)))

    def delete(self, namespace: str, key: str) -> bool:
        with self._lock:
            return self._records.pop((namespace, key), None) is not None

    def purge_expired(self, now: datetime) -> int:
        with self._lock:
            expired = [key for key, record in self._records.items() if record.is_expired(now)]
            for key in expired:
                del self._records[key]
            return len(expired)
