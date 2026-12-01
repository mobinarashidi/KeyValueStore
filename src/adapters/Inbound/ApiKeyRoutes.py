from typing import Annotated

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field

from Adapters.Inbound.ApiKeySecurity import ApiKeyHeaderValue, authorization_error
from Application.UseCases.ApiKeys.AuthorizeUseCase import Forbidden, Unauthorized
from Application.UseCases.ApiKeys.ManageApiKeysUseCase import ApiKeyNotFound, ManageApiKeysUseCase
from Domain.ApiKey import InvalidPrincipal, Principal, Role


class IssueKeyInput(BaseModel):
    user_id: Annotated[str, Field(min_length=1)]
    role: Role
    namespaces: set[Annotated[str, Field(min_length=1)]] = Field(default_factory=set)


class KeyOutput(BaseModel):
    key_id: str
    api_key: str


def create_api_key_router(manage: ManageApiKeysUseCase) -> APIRouter:
    router = APIRouter(prefix="/api-keys", tags=["API keys"])

    @router.post("", status_code=status.HTTP_201_CREATED)
    def issue_key(body: IssueKeyInput, secret: ApiKeyHeaderValue, response: Response) -> KeyOutput:
        try:
            key = manage.issue(secret, Principal(body.user_id, body.role, frozenset(body.namespaces)))
        except (Unauthorized, Forbidden) as error:
            raise authorization_error(error) from error
        except InvalidPrincipal as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        response.headers["Cache-Control"] = "no-store"
        return KeyOutput(key_id=key.key_id, api_key=key.api_key)

    @router.post("/{key_id}/rotate")
    def rotate_key(key_id: str, secret: ApiKeyHeaderValue, response: Response) -> KeyOutput:
        try:
            key = manage.rotate(secret, key_id)
        except (Unauthorized, Forbidden) as error:
            raise authorization_error(error) from error
        except ApiKeyNotFound as error:
            raise HTTPException(status_code=404, detail="API key not found") from error
        response.headers["Cache-Control"] = "no-store"
        return KeyOutput(key_id=key.key_id, api_key=key.api_key)

    @router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
    def revoke_key(key_id: str, secret: ApiKeyHeaderValue) -> Response:
        try:
            manage.revoke(secret, key_id)
        except (Unauthorized, Forbidden) as error:
            raise authorization_error(error) from error
        except ApiKeyNotFound as error:
            raise HTTPException(status_code=404, detail="API key not found") from error
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
