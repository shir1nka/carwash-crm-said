import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.dependencies import get_current_org
from app.models.user import User
from app.models.organization import Location
from app.models.api_key import ApiKey

router = APIRouter(prefix="/api-keys", tags=["api-keys"])


async def _verify_location(db: AsyncSession, location_id: str, org_id: str) -> Location:
    result = await db.execute(select(Location).where(Location.id == location_id, Location.organization_id == org_id))
    loc = result.scalar_one_or_none()
    if not loc:
        raise HTTPException(404, "Location not found")
    return loc


@router.post("/generate")
async def generate_api_key(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    key = f"cw_{secrets.token_hex(32)}"
    api_key = ApiKey(location_id=location_id, key=key)
    db.add(api_key)
    await db.commit()
    await db.refresh(api_key)
    return {"id": api_key.id, "key": key, "location_id": location_id}


@router.get("/")
async def list_api_keys(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    result = await db.execute(select(ApiKey).where(ApiKey.location_id == location_id))
    keys = result.scalars().all()
    return [{"id": k.id, "name": k.name, "is_active": k.is_active, "created_at": k.created_at.isoformat() if k.created_at else None} for k in keys]


@router.delete("/{key_id}")
async def delete_api_key(key_id: str, location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    result = await db.execute(select(ApiKey).where(ApiKey.id == key_id, ApiKey.location_id == location_id))
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(404, "API key not found")
    await db.delete(key)
    await db.commit()
    return {"status": "deleted"}
