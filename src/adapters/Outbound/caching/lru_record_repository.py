from datetime import datetime
from collections import OrderedDict
from copy import deepcopy
from threading import Lock

from application.ports.clock import Clock
from application.ports.record_repository import RecordRepository
from domain.record import Record


class LruRecordRepository:
    def __init__(self, repository: RecordRepository, clock: Clock, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("Cache capacity must be positive")
        self._repository = repository
        self._clock = clock
        self._capacity = capacity
        self._cache: OrderedDict[tuple[str, str], Record] = OrderedDict()
        self._lock = Lock()

    def _remember(self, key: tuple[str, str], record: Record) -> None:
        self._cache[key] = record
        self._cache.move_to_end(key)
        if len(self._cache) > self._capacity:
            self._cache.popitem(last=False)

    def put(self, record: Record) -> None:
        key = (record.namespace, record.key)
        snapshot = deepcopy(record)
        with self._lock:
            self._repository.put(snapshot)
            if snapshot.is_expired(self._clock()):
                self._cache.pop(key, None)
            else:
                self._remember(key, snapshot)

    def get(self, namespace: str, key: str) -> Record | None:
        cache_key = (namespace, key)
        with self._lock:
            record = self._cache.get(cache_key)
            if record is not None:
                if record.is_expired(self._clock()):
                    del self._cache[cache_key]
                    return None
                self._cache.move_to_end(cache_key)
                return deepcopy(record)

            record = self._repository.get(namespace, key)
            if record is None or record.is_expired(self._clock()):
                return None
            self._remember(cache_key, deepcopy(record))
            return record

    def delete(self, namespace: str, key: str) -> bool:
        with self._lock:
            deleted = self._repository.delete(namespace, key)
            self._cache.pop((namespace, key), None)
            return deleted

    def purge_expired(self, now: datetime) -> int:
        with self._lock:
            deleted = self._repository.purge_expired(now)
            expired = [key for key, record in self._cache.items() if record.is_expired(now)]
            for key in expired:
                del self._cache[key]
            return deleted

    def list_keys(self, namespace: str, prefix: str, limit: int, now: datetime) -> list[str]:
        return self._repository.list_keys(namespace, prefix, limit, now)
