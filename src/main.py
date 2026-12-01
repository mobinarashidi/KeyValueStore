from datetime import datetime, timezone
from os import getenv

from fastapi import FastAPI

from Adapters.Inbound.ApiKeyRoutes import create_api_key_router
from Adapters.Inbound.RecordRoutes import create_record_router
from Adapters.Outbound.InMemoryApiKeyRepository import InMemoryApiKeyRepository
from Adapters.Outbound.InMemoryRecordRepository import InMemoryRecordRepository
from Application.UseCases.Records import DeleteUseCase, GetUseCase, PutUseCase
from Application.UseCases.ApiKeys.AuthorizeUseCase import AuthorizeUseCase, digest_key
from Application.UseCases.ApiKeys.ManageApiKeysUseCase import ManageApiKeysUseCase
from Domain.ApiKey import ApiKey, Principal, Role


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_app() -> FastAPI:
    records = InMemoryRecordRepository()
    keys = InMemoryApiKeyRepository()
    bootstrap_secret = getenv("BOOTSTRAP_API_KEY")
    if bootstrap_secret:
        admin = Principal("bootstrap", Role.ADMIN, frozenset())
        keys.add(ApiKey("bootstrap", digest_key(bootstrap_secret), admin))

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
