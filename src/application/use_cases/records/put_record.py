from datetime import timedelta
from typing import Any

from application.use_cases.api_keys.authorize import Forbidden
from domain.api_key import Principal

from application.ports.clock import Clock
from application.ports.record_repository import RecordRepository
from domain.record import Record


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
        *,
        principal: Principal,
    ) -> None:
        if not principal.permits(namespace, write=True):
            raise Forbidden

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
