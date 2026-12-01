from application.api_key_digest import digest_key
from application.ports.api_key_repository import ApiKeyRepository
from domain.api_key import Principal, Role


class Unauthorized(Exception):
    pass


class Forbidden(Exception):
    pass


class AuthorizeUseCase:
    def __init__(self, repository: ApiKeyRepository) -> None:
        self.repository = repository

    def authenticate(self, secret: str | None) -> Principal:
        key = self.repository.find_by_digest(digest_key(secret)) if secret else None
        if key is None:
            raise Unauthorized

        return key.principal

    def execute(
        self, secret: str | None, namespace: str | None = None, *, write: bool = False
    ) -> Principal:
        principal = self.authenticate(secret)
        if namespace is None:
            allowed = principal.role is Role.ADMIN
        else:
            allowed = principal.permits(namespace, write=write)
        if not allowed:
            raise Forbidden
        return principal
