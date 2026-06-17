from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.dependencies import get_current_org
from app.models.user import User
from app.models.organization import Organization, Location
from app.schemas import LoginRequest, TokenResponse, OrganizationCreate, OrganizationResponse, UserCreate, UserResponse, LocationCreate, LocationResponse
from app.services import hash_password, verify_password, create_access_token, get_user_by_email

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register")
async def register(data: OrganizationCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(Organization).where(Organization.slug == data.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Slug already taken")
    org = Organization(name=data.name, slug=data.slug, address=data.address, phone=data.phone)
    db.add(org)
    await db.commit()
    await db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.post("/login")
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = await get_user_by_email(db, data.email)
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(401, "Invalid credentials")
    org_result = await db.execute(select(Organization).where(Organization.id == user.organization_id))
    org = org_result.scalar_one_or_none()
    if not org or not org.is_active:
        raise HTTPException(403, "Organization is disabled")
    token = create_access_token({"sub": user.id, "org_id": user.organization_id, "role": user.role})
    loc_result = await db.execute(
        select(Location).where(Location.organization_id == user.organization_id).limit(1)
    )
    location = loc_result.scalar_one_or_none()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role},
        "org_id": user.organization_id,
        "location_id": location.id if location else None,
    }


@router.post("/impersonate/{org_id}")
async def impersonate(org_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, _ = auth
    if user.role != "super_admin":
        raise HTTPException(403, "Only super_admin")
    org = await db.execute(select(Organization).where(Organization.id == org_id))
    org = org.scalar_one_or_none()
    if not org or not org.is_active:
        raise HTTPException(404, "Organization not found or disabled")
    admin_user = await db.execute(
        select(User).where(User.organization_id == org_id, User.role == "admin").limit(1)
    )
    admin_user = admin_user.scalar_one_or_none()
    if not admin_user:
        raise HTTPException(404, "No admin user in this organization")
    token = create_access_token({"sub": admin_user.id, "org_id": org_id, "role": admin_user.role})
    loc_result = await db.execute(
        select(Location).where(Location.organization_id == org_id).limit(1)
    )
    location = loc_result.scalar_one_or_none()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": admin_user.id, "email": admin_user.email, "full_name": admin_user.full_name, "role": admin_user.role},
        "org_id": org_id,
        "location_id": location.id if location else None,
    }


@router.get("/me")
async def get_me(auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    loc_result = await db.execute(
        select(Location).where(Location.organization_id == org_id).limit(1)
    )
    location = loc_result.scalar_one_or_none()
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "org_id": org_id,
        "location_id": location.id if location else None,
    }
