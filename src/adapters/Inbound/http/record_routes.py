from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, JsonValue

from adapters.inbound.http.api_key_security import ApiKeyHeaderValue, authorization_error
from application.errors import Forbidden, Unauthorized
from application.use_cases.api_keys.authorize import AuthorizeUseCase
from domain.api_key import Principal
from application.use_cases.records import DeleteUseCase, GetUseCase, InvalidTTL, ListKeysUseCase, PutUseCase


class RecordData(BaseModel):
    value: JsonValue
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


class RecordInput(RecordData):
    ttl_seconds: Annotated[int, Field(strict=True, gt=0)] | None = None


class RecordOutput(RecordData):
    namespace: str
    key: str
    expires_at: datetime | None


def create_record_router(
    put: PutUseCase, get: GetUseCase, delete: DeleteUseCase, authorize: AuthorizeUseCase,
    list_keys: ListKeysUseCase
) -> APIRouter:
    router = APIRouter(prefix="/namespaces/{namespace}", tags=["Records"])

    def authenticate(secret: ApiKeyHeaderValue) -> Principal:
        try:
            return authorize.authenticate(secret)
        except Unauthorized as error:
            raise authorization_error(error) from error

    @router.put("/records/{key:path}", status_code=status.HTTP_204_NO_CONTENT)
    def put_record(namespace: str, key: str, body: RecordInput, principal: Principal = Depends(authenticate)) -> Response:
        try:
            put.execute(namespace, key, body.value, body.metadata, body.ttl_seconds, principal=principal)
        except Forbidden as error:
            raise authorization_error(error) from error
        except InvalidTTL as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/records/{key:path}")
    def get_record(namespace: str, key: str, principal: Principal = Depends(authenticate)) -> RecordOutput:
        try:
            record = get.execute(namespace, key, principal=principal)
        except Forbidden as error:
            raise authorization_error(error) from error
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
        return RecordOutput(
            namespace=record.namespace,
            key=record.key,
            value=record.value,
            metadata=record.metadata,
            expires_at=record.expires_at,
        )

    @router.delete("/records/{key:path}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_record(namespace: str, key: str, principal: Principal = Depends(authenticate)) -> Response:
        try:
            deleted = delete.execute(namespace, key, principal=principal)
        except Forbidden as error:
            raise authorization_error(error) from error
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/keys")
    def list_record_keys(
        namespace: str,
        prefix: str = "",
        limit: Annotated[int, Query(ge=1, le=1000)] = 100,
        principal: Principal = Depends(authenticate),
    ) -> list[str]:
        try:
            return list_keys.execute(namespace, prefix, limit, principal=principal)
        except Forbidden as error:
            raise authorization_error(error) from error

    return router
