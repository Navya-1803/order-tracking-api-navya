
import secrets

from fastapi import (
    Depends,
    Header,
    HTTPException,
    Request,
    status,
)

from tracking_api.config import Settings, get_settings
from tracking_api.repository import OrderRepository


def get_repository(request: Request) -> OrderRepository:
    """
    Provide the application's shared order repository.
    """

    return request.app.state.repository


def require_api_key(
    x_api_key: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> str:
    """
    Verify the API key supplied in the X-API-Key header.
    """

    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key",
        )

    valid_key = any(
        secrets.compare_digest(x_api_key, allowed_key)
        for allowed_key in settings.allowed_api_keys
    )

    if not valid_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )

    return x_api_key
