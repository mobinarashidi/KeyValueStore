from datetime import timedelta
from typing import Any

from Application.Ports.Clock import Clock
from Application.Ports.RecordRepository import RecordRepository
from Domain.Record import Record


class InvalidTTL(ValueError):
    pass


class PutUseCase:
    def __init__(self, repository: RecordRepository, clock: Clock) -> None:
        self.repository = repository
        self.clock = clock

    def execute(
        self,
        namespace: str,
        key: str,
        value: Any,
        metadata: dict[str, Any] | None = None,
        ttl_seconds: int | None = None,
    ) -> None:
        expires_at = None
        if ttl_seconds is not None:
            if type(ttl_seconds) is not int or ttl_seconds <= 0:
                raise InvalidTTL("TTL must be a positive integer in seconds")
            try:
                expires_at = self.clock() + timedelta(seconds=ttl_seconds)
            except OverflowError as error:
                raise InvalidTTL("TTL exceeds the supported expiration range") from error

        record = Record(
            namespace=namespace,
            key=key,
            value=value,
            metadata=metadata if metadata is not None else {},
            expires_at=expires_at,
        )
        self.repository.put(record)
