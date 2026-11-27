from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field, JsonValue

from application.use_cases import Delete, Get, Put


class RecordInput(BaseModel):
    value: JsonValue
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


class RecordOutput(RecordInput):
    namespace: str
    key: str


def create_record_router(put: Put, get: Get, delete: Delete) -> APIRouter:
    router = APIRouter(prefix="/namespaces/{namespace}/records", tags=["Records"])

    @router.put("/{key}", status_code=status.HTTP_204_NO_CONTENT)
    def put_record(namespace: str, key: str, body: RecordInput) -> Response:
        put.execute(namespace, key, body.value, body.metadata)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/{key}")
    def get_record(namespace: str, key: str) -> RecordOutput:
        record = get.execute(namespace, key)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
        return RecordOutput(
            namespace=record.namespace,
            key=record.key,
            value=record.value,
            metadata=record.metadata,
        )

    @router.delete("/{key}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_record(namespace: str, key: str) -> Response:
        if not delete.execute(namespace, key):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
