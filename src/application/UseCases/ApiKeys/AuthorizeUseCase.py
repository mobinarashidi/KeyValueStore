from hashlib import sha256

from Application.Ports.ApiKeyRepository import ApiKeyRepository
from Domain.ApiKey import Principal, Role


class Unauthorized(Exception):
    pass


class Forbidden(Exception):
    pass


def digest_key(secret: str) -> str:
    return sha256(secret.encode("utf-8")).hexdigest()


class AuthorizeUseCase:
    def __init__(self, repository: ApiKeyRepository) -> None:
        self.repository = repository

    def execute(
        self, secret: str | None, namespace: str | None = None, *, write: bool = False
    ) -> Principal:
        key = self.repository.find_by_digest(digest_key(secret)) if secret else None
        if key is None:
            raise Unauthorized

        principal = key.principal
        if namespace is None:
            allowed = principal.role is Role.ADMIN
        else:
            allowed = principal.permits(namespace, write=write)
        if not allowed:
            raise Forbidden
        return principal
