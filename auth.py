"""API key authentication.

When `API_KEY` is configured, protected endpoints require a matching
`X-API-Key` header. When it is empty (development), auth is disabled.
"""

from fastapi import Header, HTTPException, status

from config import settings


async def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """FastAPI dependency that enforces the API key when one is configured."""
    if not settings.auth_enabled:
        return
    if x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key. Provide the X-API-Key header.",
        )
