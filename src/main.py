from fastapi import FastAPI

from adapters.http import create_record_router
from adapters.memory import InMemoryRecordRepository
from application.use_cases import Delete, Get, Put


def create_app() -> FastAPI:
    repository = InMemoryRecordRepository()
    app = FastAPI(title="Key-Value Store")
    app.include_router(create_record_router(Put(repository), Get(repository), Delete(repository)))
    return app


app = create_app()
