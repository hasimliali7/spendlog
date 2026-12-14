"""Bearer-token protection, written once and attached to a whole router."""

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .settings import api_secret

# auto_error=False -> we build the 401 ourselves instead of FastAPI's 403.
_bearer = HTTPBearer(auto_error=False)


async def authorize(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    supplied = creds.credentials if creds else ""
    # compare_digest takes the same time no matter where the strings differ.
    if not secrets.compare_digest(supplied.encode(), api_secret().encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
