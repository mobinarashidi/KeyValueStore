from datetime import datetime, timezone
from os import getenv
from pathlib import Path

from fastapi import FastAPI

from Adapters.Inbound.ApiKeyRoutes import create_api_key_router
from Adapters.Inbound.RecordRoutes import create_record_router
from Adapters.Outbound.InMemoryApiKeyRepository import InMemoryApiKeyRepository
from Adapters.Outbound.InMemoryRecordRepository import InMemoryRecordRepository
from Adapters.Outbound.LruRecordRepository import LruRecordRepository
from Adapters.Outbound.Sqlite.Database import Database
from Adapters.Outbound.Sqlite.SqliteApiKeyRepository import SqliteApiKeyRepository
from Adapters.Outbound.Sqlite.SqliteRecordRepository import SqliteRecordRepository
from Application.Ports.ApiKeyRepository import ApiKeyRepository
from Application.Ports.RecordRepository import RecordRepository
from Application.UseCases.Records import DeleteUseCase, GetUseCase, PutUseCase
from Application.UseCases.ApiKeys.AuthorizeUseCase import AuthorizeUseCase, digest_key
from Application.UseCases.ApiKeys.ManageApiKeysUseCase import ManageApiKeysUseCase
from Domain.ApiKey import ApiKey, Principal, Role


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_repositories() -> tuple[RecordRepository, ApiKeyRepository]:
    backend = getenv("STORE_BACKEND", "memory")
    bootstrap_secret = getenv("BOOTSTRAP_API_KEY")
    bootstrap_key = None
    if bootstrap_secret:
        admin = Principal("bootstrap", Role.ADMIN, frozenset())
        bootstrap_key = ApiKey("bootstrap", digest_key(bootstrap_secret), admin)

    if backend == "memory":
        keys = InMemoryApiKeyRepository()
        if bootstrap_key is not None:
            keys.add(bootstrap_key)
        return InMemoryRecordRepository(), keys

    if backend == "sqlite":
        try:
            capacity = int(getenv("CACHE_CAPACITY", "128"))
        except ValueError as error:
            raise ValueError("CACHE_CAPACITY must be a non-negative integer") from error
        if capacity < 0:
            raise ValueError("CACHE_CAPACITY must be a non-negative integer")

        database = Database(Path(getenv("SQLITE_PATH", "key-value-store.sqlite3")).resolve())
        sqlite_keys = SqliteApiKeyRepository(database)
        if bootstrap_key is not None:
            sqlite_keys.seed_bootstrap(bootstrap_key)
        records = SqliteRecordRepository(database)
        if capacity == 0:
            return records, sqlite_keys
        return LruRecordRepository(records, utc_now, capacity), sqlite_keys

    raise ValueError(f"Unknown STORE_BACKEND {backend!r}; expected memory or sqlite")


def create_app() -> FastAPI:
    records, keys = create_repositories()
    authorize = AuthorizeUseCase(keys)
    app = FastAPI(title="Key-Value Store")
    app.include_router(
        create_record_router(
            PutUseCase(records, utc_now), GetUseCase(records, utc_now), DeleteUseCase(records), authorize
        )
    )
    app.include_router(create_api_key_router(ManageApiKeysUseCase(keys, authorize)))
    return app


app = create_app()
