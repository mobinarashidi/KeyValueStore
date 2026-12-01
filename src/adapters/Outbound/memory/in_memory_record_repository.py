from copy import deepcopy
from datetime import datetime
from threading import Lock

from adapters.outbound.memory.bplus_tree import BPlusTree
from domain.record import Record


class InMemoryRecordRepository:
    def __init__(self) -> None:
        self._lock = Lock()
        self._records = BPlusTree[tuple[str, str], Record]()

    def put(self, record: Record) -> None:
        with self._lock:
            self._records.put((record.namespace, record.key), deepcopy(record))

    def get(self, namespace: str, key: str) -> Record | None:
        with self._lock:
            return deepcopy(self._records.get((namespace, key)))

    def delete(self, namespace: str, key: str) -> bool:
        with self._lock:
            return self._records.delete((namespace, key))

    def purge_expired(self, now: datetime) -> int:
        with self._lock:
            expired = [key for key, record in self._records.items_from() if record.is_expired(now)]
            for key in expired:
                self._records.delete(key)
            return len(expired)

    def list_keys(self, namespace: str, prefix: str, limit: int, now: datetime) -> list[str]:
        if limit <= 0:
            return []
        keys = []
        with self._lock:
            for (record_namespace, key), record in self._records.items_from((namespace, prefix)):
                if record_namespace != namespace or not key.startswith(prefix):
                    break
                if not record.is_expired(now):
                    keys.append(key)
                    if len(keys) == limit:
                        break
        return keys
