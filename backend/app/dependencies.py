from fastapi import Depends, HTTPException, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.user import User
from app.models.api_key import ApiKey
from app.services import decode_token


async def get_current_user(
    authorization: str = Header(None),
    db: AsyncSession = Depends(get_db),
) -> tuple[User, str] | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ", 1)[1]
    payload = decode_token(token)
    user_id = payload.get("sub")
    org_id = payload.get("org_id")
    if not user_id or not org_id:
        return None
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        return None
    return user, org_id


async def get_current_org(
    user_org: tuple[User, str] | None = Depends(get_current_user),
) -> tuple[User, str]:
    if not user_org:
        raise HTTPException(401, "Missing or invalid Authorization header")
    return user_org


async def get_api_key_location(
    x_api_key: str = Header(None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
) -> str:
    if not x_api_key:
        raise HTTPException(401, "X-API-Key header required")
    result = await db.execute(select(ApiKey).where(ApiKey.key == x_api_key, ApiKey.is_active == True))
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(401, "Invalid or inactive API key")
    return api_key.location_id


async def get_location_id(
    x_api_key: str = Header(None, alias="X-API-Key"),
    authorization: str = Header(None),
    db: AsyncSession = Depends(get_db),
) -> str | None:
    if x_api_key:
        result = await db.execute(select(ApiKey).where(ApiKey.key == x_api_key, ApiKey.is_active == True))
        api_key = result.scalar_one_or_none()
        if api_key:
            return api_key.location_id
    return None


async def get_auth_location(
    x_api_key: str = Header(None, alias="X-API-Key"),
    authorization: str = Header(None),
    db: AsyncSession = Depends(get_db),
) -> tuple[str, str] | None:
    if x_api_key:
        result = await db.execute(select(ApiKey).where(ApiKey.key == x_api_key, ApiKey.is_active == True))
        api_key = result.scalar_one_or_none()
        if api_key:
            return ("api_key", api_key.location_id)
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
        payload = decode_token(token)
        user_id = payload.get("sub")
        org_id = payload.get("org_id")
        if user_id and org_id:
            user = await db.execute(select(User).where(User.id == user_id, User.is_active == True))
            if user.scalar_one_or_none():
                return ("jwt", org_id)
    raise HTTPException(401, "Valid X-API-Key or Authorization header required")
