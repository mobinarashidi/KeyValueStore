from dataclasses import dataclass
from datetime import datetime
from typing import Any

from Application.Ports.Clock import Clock
from Application.Ports.RecordRepository import RecordRepository


@dataclass(frozen=True)
class GetResult:
    namespace: str
    key: str
    value: Any
    metadata: dict[str, Any]
    expires_at: datetime | None


class GetUseCase:
    def __init__(self, repository: RecordRepository, clock: Clock) -> None:
        self.repository = repository
        self.clock = clock

    def execute(self, namespace: str, key: str) -> GetResult | None:
        record = self.repository.get(namespace, key)
        if record is None or record.is_expired(self.clock()):
            return None
        return GetResult(
            namespace=record.namespace,
            key=record.key,
            value=record.value,
            metadata=record.metadata,
            expires_at=record.expires_at,
        )
