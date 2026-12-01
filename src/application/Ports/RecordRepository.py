from typing import Protocol

from Domain.Record import Record


class RecordRepository(Protocol):
    def put(self, record: Record) -> None: ...

    def get(self, namespace: str, key: str) -> Record | None: ...

    def delete(self, namespace: str, key: str) -> bool: ...
