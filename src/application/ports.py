from datetime import datetime
from typing import Protocol

from Domain.Record import Record


class Clock(Protocol):
    def __call__(self) -> datetime: ...


class RecordRepository(Protocol):
    def put(self, record: Record) -> None: ...

    def get(self, namespace: str, key: str) -> Record | None: ...

    def delete(self, namespace: str, key: str) -> bool: ...
