from application.use_cases.api_keys.authorize import Forbidden
from domain.api_key import Principal

from application.ports.record_repository import RecordRepository


class DeleteUseCase:
    def __init__(self, repository: RecordRepository) -> None:
        self.repository = repository

    def execute(self, namespace: str, key: str, *, principal: Principal) -> bool:
        if not principal.permits(namespace, write=True):
            raise Forbidden

        return self.repository.delete(namespace, key)
