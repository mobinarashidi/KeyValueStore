from datetime import datetime
from typing import Protocol

from domain.record import Record


class RecordRepository(Protocol):
    def put(self, record: Record) -> None: ...

    def get(self, namespace: str, key: str) -> Record | None: ...

    def delete(self, namespace: str, key: str) -> bool: ...

    def purge_expired(self, now: datetime) -> int: ...
