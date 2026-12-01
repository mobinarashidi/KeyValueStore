from dataclasses import dataclass
from datetime import datetime
from typing import Any

from application.use_cases.api_keys.authorize import Forbidden
from domain.api_key import Principal

from application.ports.clock import Clock
from application.ports.record_repository import RecordRepository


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

    def execute(self, namespace: str, key: str, *, principal: Principal) -> GetResult | None:
        if not principal.permits(namespace):
            raise Forbidden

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
