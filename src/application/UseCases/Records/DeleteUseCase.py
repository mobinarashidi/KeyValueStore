from Application.Ports.RecordRepository import RecordRepository


class DeleteUseCase:
    def __init__(self, repository: RecordRepository) -> None:
        self.repository = repository

    def execute(self, namespace: str, key: str) -> bool:
        return self.repository.delete(namespace, key)
