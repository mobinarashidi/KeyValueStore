from typing import Annotated

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from Application.UseCases.ApiKeys.AuthorizeUseCase import Forbidden, Unauthorized


ApiKeyHeaderValue = Annotated[str | None, Security(APIKeyHeader(name="X-API-Key", auto_error=False))]


def authorization_error(error: Unauthorized | Forbidden) -> HTTPException:
    if isinstance(error, Unauthorized):
        return HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key",
            headers={"WWW-Authenticate": "APIKey"},
        )
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
