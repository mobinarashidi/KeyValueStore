from copy import deepcopy

from Domain.Record import Record


class InMemoryRecordRepository:
    def __init__(self) -> None:
        self._records: dict[tuple[str, str], Record] = {}

    def put(self, record: Record) -> None:
        self._records[record.namespace, record.key] = deepcopy(record)

    def get(self, namespace: str, key: str) -> Record | None:
        return deepcopy(self._records.get((namespace, key)))

    def delete(self, namespace: str, key: str) -> bool:
        return self._records.pop((namespace, key), None) is not None
