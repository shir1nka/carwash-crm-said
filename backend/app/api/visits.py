from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.dependencies import get_current_org
from app.models.api_key import ApiKey
from app.services import decode_token
from app.models.user import User
from app.models.visit import Visit, VisitStatus
from app.models.organization import Location
from app.models.tariff import Tariff
from app.models.audit_log import AuditLog
from app.models.client import Client
from app.schemas import VisitCreate, VisitUpdate, VisitResponse, AuditLogResponse

router = APIRouter(prefix="/visits", tags=["visits"])


@router.post("/", response_model=VisitResponse)
async def create_visit(
    data: VisitCreate,
    authorization: str = Header(None),
    x_api_key: str = Header(None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
):
    location_id = None
    if x_api_key:
        result = await db.execute(select(ApiKey).where(ApiKey.key == x_api_key, ApiKey.is_active == True))
        api_key = result.scalar_one_or_none()
        if api_key:
            location_id = api_key.location_id
    if not location_id and authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
        payload = decode_token(token)
        user_id = payload.get("sub")
        org_id = payload.get("org_id")
        if user_id and org_id:
            result = await db.execute(select(User).where(User.id == user_id, User.is_active == True))
            user = result.scalar_one_or_none()
            if not user:
                raise HTTPException(401, "User not found or inactive")
            if data.location_id:
                result = await db.execute(
                    select(Location).where(Location.id == data.location_id, Location.organization_id == org_id)
                )
                if not result.scalar_one_or_none():
                    raise HTTPException(403, "Location does not belong to your organization")
                location_id = data.location_id
            else:
                raise HTTPException(422, "location_id is required for JWT auth")
    if not location_id:
        raise HTTPException(401, "Provide JWT (Bearer) or X-API-Key header")

    now = datetime.now(timezone.utc)
    visit = Visit(
        location_id=location_id,
        plate_number=data.plate_number,
        car_model=data.car_model,
        post_number=data.post_number,
        plate_photo=data.plate_photo,
        session_id=data.session_id,
    )
    db.add(visit)
    result = await db.execute(select(Client).where(Client.plate_number == data.plate_number))
    client = result.scalar_one_or_none()
    if client:
        client.visit_count = (client.visit_count or 0) + 1
        client.last_seen = now
    else:
        client = Client(plate_number=data.plate_number, first_seen=now, last_seen=now)
        db.add(client)
    await db.commit()
    await db.refresh(visit)
    return VisitResponse.model_validate(visit)


def _log(db, visit_id, entity_type, entity_id, field, old, new, action, changed_by):
    if old == new:
        return
    log = AuditLog(
        visit_id=visit_id, entity_type=entity_type, entity_id=entity_id,
        field=field, old_value=str(old) if old is not None else None,
        new_value=str(new) if new is not None else None,
        action=action, changed_by=changed_by,
    )
    db.add(log)


@router.patch("/{visit_id}", response_model=VisitResponse)
async def update_visit(visit_id: str, data: VisitUpdate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(select(Visit).where(Visit.id == visit_id))
    visit = result.scalar_one_or_none()
    if not visit:
        raise HTTPException(404, "Visit not found")
    changed_by = data.changed_by or user.email
    if data.tariff_code is not None and data.tariff_code != visit.tariff_code:
        old_code = visit.tariff_code
        old_price = visit.tariff_price
        visit.tariff_code = data.tariff_code
        tariff_result = await db.execute(select(Tariff).where(Tariff.code == data.tariff_code, Tariff.location_id == visit.location_id))
        tariff = tariff_result.scalar_one_or_none()
        if tariff:
            visit.tariff_price = tariff.price
        price_diff = visit.tariff_price - old_price
        if price_diff != 0:
            cl = await db.execute(select(Client).where(Client.plate_number == visit.plate_number))
            cl = cl.scalar_one_or_none()
            if cl:
                cl.total_spent = (cl.total_spent or 0) + price_diff
        _log(db, visit.id, "visit", visit.id, "tariff_code", old_code, data.tariff_code, "update", changed_by)
    if data.employee_id is not None and data.employee_id != visit.employee_id:
        old_emp = visit.employee_id
        visit.employee_id = data.employee_id
        _log(db, visit.id, "visit", visit.id, "employee_id", old_emp, data.employee_id, "update", changed_by)
    if data.status is not None and data.status != visit.status:
        old_st = visit.status.value if visit.status else None
        visit.status = data.status
        if data.status == VisitStatus.exited:
            visit.exited_at = datetime.now(timezone.utc)
        _log(db, visit.id, "visit", visit.id, "status", old_st, data.status.value, "update", changed_by)
    await db.commit()
    await db.refresh(visit)
    return VisitResponse.model_validate(visit)


@router.get("/{visit_id}/log", response_model=list[AuditLogResponse])
async def get_visit_log(visit_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(AuditLog).where(AuditLog.visit_id == visit_id).order_by(AuditLog.created_at.desc())
    )
    return [AuditLogResponse.model_validate(l) for l in result.scalars().all()]


@router.get("/", response_model=list[VisitResponse])
async def list_visits(location_id: str, skip: int = 0, limit: int = 100, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Visit).where(Visit.location_id == location_id).order_by(Visit.entered_at.desc()).offset(skip).limit(limit)
    )
    return [VisitResponse.model_validate(v) for v in result.scalars().all()]


@router.get("/active", response_model=list[VisitResponse])
async def active_visits(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Visit).where(
            Visit.location_id == location_id,
            Visit.status.in_([VisitStatus.entered, VisitStatus.at_post, VisitStatus.washing])
        )
    )
    return [VisitResponse.model_validate(v) for v in result.scalars().all()]


@router.get("/by-plate/{plate}")
async def get_visits_by_plate(plate: str, location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Visit).where(Visit.plate_number == plate, Visit.location_id == location_id)
        .order_by(Visit.entered_at.desc()).limit(20)
    )
    return [VisitResponse.model_validate(v) for v in result.scalars().all()]


@router.get("/{visit_id}", response_model=VisitResponse)
async def get_visit(visit_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(select(Visit).where(Visit.id == visit_id))
    visit = result.scalar_one_or_none()
    if not visit:
        raise HTTPException(404, "Visit not found")
    return VisitResponse.model_validate(visit)
