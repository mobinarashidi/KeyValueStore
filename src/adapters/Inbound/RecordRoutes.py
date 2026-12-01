from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field, JsonValue

from Adapters.Inbound.ApiKeySecurity import ApiKeyHeaderValue, authorization_error
from Application.UseCases.ApiKeys.AuthorizeUseCase import AuthorizeUseCase, Forbidden, Unauthorized
from Application.UseCases.Records import DeleteUseCase, GetUseCase, InvalidTTL, PutUseCase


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
    put: PutUseCase, get: GetUseCase, delete: DeleteUseCase, authorize: AuthorizeUseCase
) -> APIRouter:
    router = APIRouter(prefix="/namespaces/{namespace}/records", tags=["Records"])

    def check_access(secret: str | None, namespace: str, *, write: bool = False) -> None:
        try:
            authorize.execute(secret, namespace, write=write)
        except (Unauthorized, Forbidden) as error:
            raise authorization_error(error) from error

    @router.put("/{key}", status_code=status.HTTP_204_NO_CONTENT)
    def put_record(namespace: str, key: str, body: RecordInput, secret: ApiKeyHeaderValue) -> Response:
        check_access(secret, namespace, write=True)
        try:
            put.execute(namespace, key, body.value, body.metadata, body.ttl_seconds)
        except InvalidTTL as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/{key}")
    def get_record(namespace: str, key: str, secret: ApiKeyHeaderValue) -> RecordOutput:
        check_access(secret, namespace)
        record = get.execute(namespace, key)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
        return RecordOutput(
            namespace=record.namespace,
            key=record.key,
            value=record.value,
            metadata=record.metadata,
            expires_at=record.expires_at,
        )

    @router.delete("/{key}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_record(namespace: str, key: str, secret: ApiKeyHeaderValue) -> Response:
        check_access(secret, namespace, write=True)
        if not delete.execute(namespace, key):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
