from typing import Any

from application.ports import RecordRepository
from domain.record import Record


class Put:
    def __init__(self, repository: RecordRepository) -> None:
        self.repository = repository

    def execute(
        self,
        namespace: str,
        key: str,
        value: Any,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        record = Record(namespace, key, value, metadata if metadata is not None else {})
        self.repository.put(record)


class Get:
    def __init__(self, repository: RecordRepository) -> None:
        self.repository = repository

    def execute(self, namespace: str, key: str) -> Record | None:
        return self.repository.get(namespace, key)


class Delete:
    def __init__(self, repository: RecordRepository) -> None:
        self.repository = repository

    def execute(self, namespace: str, key: str) -> bool:
        return self.repository.delete(namespace, key)
