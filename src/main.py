from datetime import datetime, timezone

from fastapi import FastAPI

from Adapters.Inbound.Http import create_record_router
from Adapters.Outbound.Memory import InMemoryRecordRepository
from Application.UseCases import DeleteUseCase, GetUseCase, PutUseCase


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_app() -> FastAPI:
    repository = InMemoryRecordRepository()
    app = FastAPI(title="Key-Value Store")
    app.include_router(
        create_record_router(PutUseCase(repository, utc_now), GetUseCase(repository, utc_now), DeleteUseCase(repository))
    )
    return app


app = create_app()
