from dataclasses import dataclass
from secrets import token_urlsafe
from uuid import uuid4

from application.ports.api_key_repository import ApiKeyRepository
from application.use_cases.api_keys.authorize import AuthorizeUseCase
from application.api_key_digest import digest_key
from domain.api_key import ApiKey, Principal


class ApiKeyNotFound(Exception):
    pass


@dataclass(frozen=True)
class IssuedApiKey:
    key_id: str
    api_key: str


class ManageApiKeysUseCase:
    def __init__(self, repository: ApiKeyRepository, authorize: AuthorizeUseCase) -> None:
        self.repository = repository
        self.authorize = authorize

    def issue(self, secret: str | None, principal: Principal) -> IssuedApiKey:
        self.authorize.execute(secret)
        key_id = uuid4().hex
        api_key = token_urlsafe(32)
        self.repository.add(ApiKey(key_id, digest_key(api_key), principal))
        return IssuedApiKey(key_id, api_key)

    def rotate(self, secret: str | None, key_id: str) -> IssuedApiKey:
        self.authorize.execute(secret)
        api_key = token_urlsafe(32)
        if not self.repository.rotate(key_id, digest_key(api_key)):
            raise ApiKeyNotFound
        return IssuedApiKey(key_id, api_key)

    def revoke(self, secret: str | None, key_id: str) -> None:
        self.authorize.execute(secret)
        if not self.repository.revoke(key_id):
            raise ApiKeyNotFound
