from application.errors import Forbidden
from application.ports.clock import Clock
from application.ports.record_repository import RecordRepository
from domain.api_key import Principal


class ListKeysUseCase:
    def __init__(self, repository: RecordRepository, clock: Clock) -> None:
        self.repository = repository
        self.clock = clock

    def execute(
        self, namespace: str, prefix: str = "", limit: int = 100, *, principal: Principal
    ) -> list[str]:
        if not principal.permits(namespace):
            raise Forbidden
        return self.repository.list_keys(namespace, prefix, limit, self.clock())
