from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app.dependencies import get_current_org, get_auth_location
from app.models.user import User
from app.models.visit import Visit, VisitStatus
from app.models.organization import Location, Organization
from app.models.tariff import Tariff
from app.models.attendance import AttendanceLog, AttendanceEvent
from app.models.client import Client
from app.services import hash_password
from pydantic import BaseModel
from app.schemas import (
    TariffCreate, TariffUpdate, TariffResponse,
    EmployeeCreate, EmployeeUpdate, EmployeeResponse,
    ShiftResponse, ShiftTodayResponse, AttendanceLogResponse,
    LocationCreate, LocationUpdate, LocationResponse,
    OrganizationCreate, OrganizationUpdate, OrganizationResponse,
    UserCreate, UserUpdate, UserResponse,
    CameraCreate, CameraUpdate, CameraResponse,
    AttendanceRequest, ShiftOpenRequest, ShiftCloseRequest,
    EmployeeFaceUpload,
    ClientResponse, ClientUpdate,
    VisitResponse,
)
from app.models.employee import Employee
from app.models.shift import Shift
from app.models.camera import Camera
from datetime import date, datetime, timedelta, timezone
import io
import json

router = APIRouter(tags=["management"])


async def _verify_location(db: AsyncSession, location_id: str, org_id: str) -> Location:
    result = await db.execute(select(Location).where(Location.id == location_id, Location.organization_id == org_id))
    loc = result.scalar_one_or_none()
    if not loc:
        raise HTTPException(404, "Location not found")
    return loc


def _parse_tariff(t):
    d = {c.name: getattr(t, c.name) for c in t.__table__.columns}
    if d.get("detection_tags") and isinstance(d["detection_tags"], str):
        d["detection_tags"] = json.loads(d["detection_tags"])
    elif d.get("detection_tags") is None:
        d["detection_tags"] = None
    return TariffResponse(**d)


@router.post("/locations", response_model=LocationResponse)
async def create_location(data: LocationCreate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    loc = Location(organization_id=org_id, name=data.name, address=data.address,
                   phone=data.phone, post_count=data.post_count)
    db.add(loc)
    await db.commit()
    await db.refresh(loc)
    return LocationResponse.model_validate(loc)


@router.get("/locations", response_model=list[LocationResponse])
async def list_locations(auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(select(Location).where(Location.organization_id == org_id))
    return [LocationResponse.model_validate(l) for l in result.scalars().all()]


@router.post("/tariffs", response_model=TariffResponse)
async def create_tariff(data: TariffCreate, location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    tariff = Tariff(location_id=location_id, code=data.code, name=data.name,
                    description=data.description, price=data.price,
                    detection_tags=json.dumps(data.detection_tags) if data.detection_tags else None)
    db.add(tariff)
    await db.commit()
    await db.refresh(tariff)
    return _parse_tariff(tariff)


@router.get("/tariffs", response_model=list[TariffResponse])
async def list_tariffs(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    result = await db.execute(select(Tariff).where(Tariff.location_id == location_id, Tariff.is_active == True))
    return [_parse_tariff(t) for t in result.scalars().all()]


@router.post("/employees", response_model=EmployeeResponse)
async def create_employee(data: EmployeeCreate, location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    emp = Employee(location_id=location_id, full_name=data.full_name, phone=data.phone,
                   payment_type=data.payment_type, payment_value=data.payment_value, fixed_salary=data.fixed_salary)
    db.add(emp)
    await db.commit()
    await db.refresh(emp)
    return EmployeeResponse.model_validate(emp)


@router.get("/employees", response_model=list[EmployeeResponse])
async def list_employees(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    result = await db.execute(select(Employee).where(Employee.location_id == location_id, Employee.is_active == True))
    return [EmployeeResponse.model_validate(e) for e in result.scalars().all()]


@router.get("/shifts", response_model=list[ShiftResponse])
async def list_shifts(location_id: str, day: date | None = None, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    q = select(Shift).where(Shift.location_id == location_id)
    if day:
        q = q.where(Shift.date == day)
    q = q.order_by(Shift.date.desc())
    result = await db.execute(q)
    return [ShiftResponse.model_validate(s) for s in result.scalars().all()]


@router.get("/shifts/{shift_id}/cash_end")
async def shift_cash_end(shift_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Shift).join(Location).where(Shift.id == shift_id, Location.organization_id == org_id)
    )
    shift = result.scalar_one_or_none()
    if not shift:
        raise HTTPException(404, "Shift not found")
    closed_at = shift.closed_at or datetime.now(timezone.utc)
    visits = await db.execute(
        select(func.coalesce(func.sum(Visit.tariff_price), 0)).where(
            Visit.location_id == shift.location_id,
            Visit.status.in_([VisitStatus.completed, VisitStatus.exited]),
            Visit.entered_at >= shift.opened_at,
            Visit.entered_at <= closed_at,
        )
    )
    total = visits.scalar() or 0
    return {"shift_id": shift_id, "cash_end": total}


@router.get("/dashboard")
async def dashboard(location_id: str, period: str = "day",
                    auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    today = date.today()
    if period == "week":
        start = today - timedelta(days=7)
    elif period == "month":
        start = today.replace(day=1)
    else:
        start = today
    q = select(Visit).where(Visit.location_id == location_id, func.date(Visit.entered_at) >= start)
    result = await db.execute(q)
    visits = result.scalars().all()
    total_visits = len(visits)
    total_revenue = sum(v.tariff_price for v in visits if v.tariff_price)
    active = [v for v in visits if v.status in (VisitStatus.entered, VisitStatus.at_post, VisitStatus.washing)]
    tariff_breakdown = {}
    employees_breakdown = {}
    for v in visits:
        code = v.tariff_code or "unknown"
        tariff_breakdown[code] = tariff_breakdown.get(code, 0) + 1
        if v.employee_id:
            employees_breakdown[v.employee_id] = employees_breakdown.get(v.employee_id, 0) + 1
    top_employees = sorted(employees_breakdown.items(), key=lambda x: -x[1])[:5]
    employees_list = await db.execute(select(Employee).where(Employee.location_id == location_id))
    emp_map = {e.id: e.full_name for e in employees_list.scalars().all()}
    return {
        "total_visits": total_visits,
        "total_revenue": total_revenue,
        "active_visits": len(active),
        "average_check": round(total_revenue / total_visits, 2) if total_visits else 0,
        "tariff_breakdown": tariff_breakdown,
        "top_employees": [{"employee_id": eid, "full_name": emp_map.get(eid, eid[:8]), "count": cnt} for eid, cnt in top_employees],
    }


@router.get("/reports")
async def reports(location_id: str, date_from: date | None = None, date_to: date | None = None,
                  auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    q = select(Visit).where(Visit.location_id == location_id)
    if date_from:
        q = q.where(func.date(Visit.entered_at) >= date_from)
    if date_to:
        q = q.where(func.date(Visit.entered_at) <= date_to)
    result = await db.execute(q)
    visits = result.scalars().all()

    total = len(visits)
    revenue = sum(v.tariff_price for v in visits if v.tariff_price)
    breakdown = {}
    for v in visits:
        code = v.tariff_code or "unknown"
        breakdown[code] = breakdown.get(code, 0) + 1
    by_employee = {}
    for v in visits:
        if v.employee_id:
            by_employee[v.employee_id] = by_employee.get(v.employee_id, 0) + 1

    return {
        "total_visits": total,
        "total_revenue": revenue,
        "tariff_breakdown": breakdown,
        "visits_by_employee": {k: v for k, v in sorted(by_employee.items(), key=lambda x: -x[1])},
    }


@router.get("/users", response_model=list[UserResponse])
async def list_users(auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(select(User).where(User.organization_id == org_id).order_by(User.created_at.desc()))
    return [UserResponse.model_validate(u) for u in result.scalars().all()]


@router.post("/users", response_model=UserResponse, status_code=201)
async def create_user(data: UserCreate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(409, "User with this email already exists")
    new_user = User(
        organization_id=org_id,
        email=data.email,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        role=data.role,
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return UserResponse.model_validate(new_user)


@router.patch("/users/{user_id}", response_model=UserResponse)
async def update_user(user_id: str, data: UserUpdate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(select(User).where(User.id == user_id, User.organization_id == org_id))
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(404, "User not found")
    if data.full_name is not None:
        target.full_name = data.full_name
    if data.role is not None:
        target.role = data.role
    if data.is_active is not None:
        target.is_active = data.is_active
    await db.commit()
    await db.refresh(target)
    return UserResponse.model_validate(target)


@router.patch("/locations/{location_id}", response_model=LocationResponse)
async def update_location(location_id: str, data: LocationUpdate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    loc = await _verify_location(db, location_id, org_id)
    if data.name is not None:
        loc.name = data.name
    if data.address is not None:
        loc.address = data.address
    if data.phone is not None:
        loc.phone = data.phone
    if data.post_count is not None:
        loc.post_count = data.post_count
    if data.is_active is not None:
        loc.is_active = data.is_active
    await db.commit()
    await db.refresh(loc)
    return LocationResponse.model_validate(loc)


@router.delete("/locations/{location_id}", status_code=204)
async def delete_location(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    loc = await _verify_location(db, location_id, org_id)
    await db.delete(loc)
    await db.commit()


@router.patch("/tariffs/{tariff_id}", response_model=TariffResponse)
async def update_tariff(tariff_id: str, data: TariffUpdate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Tariff).join(Location).where(Tariff.id == tariff_id, Location.organization_id == org_id)
    )
    tariff = result.scalar_one_or_none()
    if not tariff:
        raise HTTPException(404, "Tariff not found")
    if data.code is not None:
        tariff.code = data.code
    if data.name is not None:
        tariff.name = data.name
    if data.description is not None:
        tariff.description = data.description
    if data.price is not None:
        tariff.price = data.price
    if data.detection_tags is not None:
        tariff.detection_tags = json.dumps(data.detection_tags)
    if data.is_active is not None:
        tariff.is_active = data.is_active
    await db.commit()
    await db.refresh(tariff)
    return _parse_tariff(tariff)


@router.delete("/tariffs/{tariff_id}", status_code=204)
async def delete_tariff(tariff_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Tariff).join(Location).where(Tariff.id == tariff_id, Location.organization_id == org_id)
    )
    tariff = result.scalar_one_or_none()
    if not tariff:
        raise HTTPException(404, "Tariff not found")
    await db.delete(tariff)
    await db.commit()


@router.patch("/employees/{employee_id}", response_model=EmployeeResponse)
async def update_employee(employee_id: str, data: EmployeeUpdate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Employee).join(Location).where(Employee.id == employee_id, Location.organization_id == org_id)
    )
    emp = result.scalar_one_or_none()
    if not emp:
        raise HTTPException(404, "Employee not found")
    if data.full_name is not None:
        emp.full_name = data.full_name
    if data.phone is not None:
        emp.phone = data.phone
    if data.payment_type is not None:
        emp.payment_type = data.payment_type
    if data.payment_value is not None:
        emp.payment_value = data.payment_value
    if data.fixed_salary is not None:
        emp.fixed_salary = data.fixed_salary
    if data.is_active is not None:
        emp.is_active = data.is_active
    await db.commit()
    await db.refresh(emp)
    return EmployeeResponse.model_validate(emp)


# ─── Camera CRUD ───────────────────────────────────────────────────────────


@router.get("/locations/{location_id}/cameras", response_model=list[CameraResponse])
async def list_cameras(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    result = await db.execute(select(Camera).where(Camera.location_id == location_id))
    return [CameraResponse.model_validate(c) for c in result.scalars().all()]


@router.post("/locations/{location_id}/cameras", response_model=CameraResponse, status_code=201)
async def create_camera(location_id: str, data: CameraCreate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    cam = Camera(location_id=location_id, name=data.name, rtsp_url=data.rtsp_url)
    db.add(cam)
    await db.commit()
    await db.refresh(cam)
    return CameraResponse.model_validate(cam)


@router.patch("/cameras/{camera_id}", response_model=CameraResponse)
async def update_camera(camera_id: str, data: CameraUpdate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Camera).join(Location).where(Camera.id == camera_id, Location.organization_id == org_id)
    )
    cam = result.scalar_one_or_none()
    if not cam:
        raise HTTPException(404, "Camera not found")
    if data.name is not None:
        cam.name = data.name
    if data.rtsp_url is not None:
        cam.rtsp_url = data.rtsp_url
    if data.stream_url is not None:
        cam.stream_url = data.stream_url
    if data.is_active is not None:
        cam.is_active = data.is_active
    await db.commit()
    await db.refresh(cam)
    return CameraResponse.model_validate(cam)


@router.delete("/cameras/{camera_id}", status_code=204)
async def delete_camera(camera_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Camera).join(Location).where(Camera.id == camera_id, Location.organization_id == org_id)
    )
    cam = result.scalar_one_or_none()
    if not cam:
        raise HTTPException(404, "Camera not found")
    await db.delete(cam)
    await db.commit()


# ─── Attendance & Shift Auto-Management ─────────────────────────────────────


async def _get_or_open_shift(db: AsyncSession, location_id: str) -> Shift:
    today = date.today()
    result = await db.execute(
        select(Shift).where(Shift.location_id == location_id, Shift.date == today, Shift.is_open == True)
    )
    shift = result.scalar_one_or_none()
    if not shift:
        shift = Shift(location_id=location_id, date=today, is_open=True, opened_at=datetime.now(timezone.utc), opened_by="auto")
        db.add(shift)
        await db.flush()
    return shift


async def _try_close_shift(db: AsyncSession, location_id: str):
    today = date.today()
    shift_result = await db.execute(
        select(Shift).where(Shift.location_id == location_id, Shift.date == today, Shift.is_open == True)
    )
    shift = shift_result.scalar_one_or_none()
    if not shift:
        return
    rows = await db.execute(
        select(AttendanceLog.employee_id, AttendanceLog.event)
        .where(AttendanceLog.location_id == location_id, func.date(AttendanceLog.timestamp) == today)
        .distinct()
    )
    seen = {}
    for emp_id, evt in rows.all():
        seen[emp_id] = evt.value
    still_working = [eid for eid, evt in seen.items() if evt == "check_in"]
    if len(still_working) == 0:
        shift.is_open = False
        shift.closed_at = datetime.now(timezone.utc)
        shift.closed_by = "auto"


@router.post("/attendance/check-in")
async def attendance_check_in(
    data: AttendanceRequest,
    db: AsyncSession = Depends(get_db),
    auth_info: tuple[str, str] = Depends(get_auth_location),
):
    auth_type, auth_id = auth_info
    if auth_type == "api_key":
        effective_loc = auth_id
    else:
        effective_loc = data.location_id
        if not effective_loc:
            raise HTTPException(400, "location_id required in body")
        await _verify_location(db, effective_loc, auth_id)
    emp = await db.execute(select(Employee).where(Employee.id == data.employee_id, Employee.location_id == effective_loc))
    if not emp.scalar_one_or_none():
        raise HTTPException(404, "Employee not found in this location")
    shift = await _get_or_open_shift(db, effective_loc)
    log = AttendanceLog(
        employee_id=data.employee_id, location_id=effective_loc,
        event=AttendanceEvent.check_in, face_confidence=data.face_confidence,
    )
    db.add(log)
    await db.commit()
    return {"event": "check_in", "employee_id": data.employee_id, "shift_id": shift.id}


@router.post("/attendance/check-out")
async def attendance_check_out(
    data: AttendanceRequest,
    db: AsyncSession = Depends(get_db),
    auth_info: tuple[str, str] = Depends(get_auth_location),
):
    auth_type, auth_id = auth_info
    if auth_type == "api_key":
        effective_loc = auth_id
    else:
        effective_loc = data.location_id
        if not effective_loc:
            raise HTTPException(400, "location_id required in body")
        await _verify_location(db, effective_loc, auth_id)
    emp = await db.execute(select(Employee).where(Employee.id == data.employee_id, Employee.location_id == effective_loc))
    if not emp.scalar_one_or_none():
        raise HTTPException(404, "Employee not found in this location")
    log = AttendanceLog(
        employee_id=data.employee_id, location_id=effective_loc,
        event=AttendanceEvent.check_out, face_confidence=data.face_confidence,
    )
    db.add(log)
    await db.flush()
    await _try_close_shift(db, effective_loc)
    await db.commit()
    return {"event": "check_out", "employee_id": data.employee_id}


@router.get("/attendance/today")
async def attendance_today(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    today = date.today()
    checked_in = await db.execute(
        select(AttendanceLog).where(
            AttendanceLog.location_id == location_id,
            AttendanceLog.event == AttendanceEvent.check_in,
            func.date(AttendanceLog.timestamp) == today,
        )
    )
    checked_out = await db.execute(
        select(AttendanceLog).where(
            AttendanceLog.location_id == location_id,
            AttendanceLog.event == AttendanceEvent.check_out,
            func.date(AttendanceLog.timestamp) == today,
        )
    )
    in_ids = {r.employee_id for r in checked_in.scalars().all()}
    out_ids = {r.employee_id for r in checked_out.scalars().all()}
    active_ids = in_ids - out_ids
    employees = await db.execute(select(Employee).where(Employee.location_id == location_id))
    emp_map = {e.id: e.full_name for e in employees.scalars().all()}
    return {
        "active": [{"employee_id": eid, "full_name": emp_map.get(eid, "Unknown")} for eid in active_ids],
        "count": len(active_ids),
    }


@router.get("/attendance/history")
async def attendance_history(
    location_id: str, date_from: date | None = None, date_to: date | None = None,
    auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db),
):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    q = select(AttendanceLog).where(AttendanceLog.location_id == location_id)
    if date_from:
        q = q.where(func.date(AttendanceLog.timestamp) >= date_from)
    if date_to:
        q = q.where(func.date(AttendanceLog.timestamp) <= date_to)
    q = q.order_by(AttendanceLog.timestamp.desc())
    result = await db.execute(q)
    logs = result.scalars().all()
    employees = await db.execute(select(Employee).where(Employee.location_id == location_id))
    emp_map = {e.id: e.full_name for e in employees.scalars().all()}
    return [
        AttendanceLogResponse(
            id=l.id, employee_id=l.employee_id, employee_name=emp_map.get(l.employee_id),
            event=l.event.value, face_confidence=l.face_confidence, timestamp=l.timestamp,
        )
        for l in logs
    ]


@router.get("/shifts/today")
async def shifts_today(location_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    today = date.today()
    shift_result = await db.execute(
        select(Shift).where(Shift.location_id == location_id, Shift.date == today, Shift.is_open == True)
    )
    shift = shift_result.scalar_one_or_none()
    checked_in = await db.execute(
        select(AttendanceLog).where(AttendanceLog.location_id == location_id,
                                     AttendanceLog.event == AttendanceEvent.check_in,
                                     func.date(AttendanceLog.timestamp) == today)
    )
    checked_out = await db.execute(
        select(AttendanceLog).where(AttendanceLog.location_id == location_id,
                                     AttendanceLog.event == AttendanceEvent.check_out,
                                     func.date(AttendanceLog.timestamp) == today)
    )
    in_ids = {r.employee_id for r in checked_in.scalars().all()}
    out_ids = {r.employee_id for r in checked_out.scalars().all()}
    active_ids = list(in_ids - out_ids)
    visits_today = await db.execute(
        select(Visit).where(Visit.location_id == location_id, func.date(Visit.entered_at) == today)
    )
    visits = visits_today.scalars().all()
    total_visits = len(visits)
    total_revenue = sum(v.tariff_price for v in visits if v.tariff_price)
    return ShiftTodayResponse(
        shift=ShiftResponse.model_validate(shift) if shift else None,
        active_employees=active_ids,
        total_visits=total_visits,
        total_revenue=total_revenue,
    )


@router.post("/shifts/open")
async def shift_open(data: ShiftOpenRequest, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, data.location_id, org_id)
    shift = await _get_or_open_shift(db, data.location_id)
    shift.opened_by = "manual"
    await db.commit()
    await db.refresh(shift)
    return ShiftResponse.model_validate(shift)


@router.post("/shifts/{shift_id}/close")
async def shift_close(shift_id: str, data: ShiftCloseRequest, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, data.location_id, org_id)
    result = await db.execute(select(Shift).where(Shift.id == shift_id, Shift.location_id == data.location_id))
    shift = result.scalar_one_or_none()
    if not shift:
        raise HTTPException(404, "Shift not found")
    shift.is_open = False
    shift.closed_at = datetime.utcnow()
    shift.closed_by = "manual"
    await db.commit()
    await db.refresh(shift)
    return ShiftResponse.model_validate(shift)


@router.put("/employees/{employee_id}/face")
async def employee_upload_face(employee_id: str, data: EmployeeFaceUpload,
                                auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Employee).join(Location).where(Employee.id == employee_id, Location.organization_id == org_id)
    )
    emp = result.scalar_one_or_none()
    if not emp:
        raise HTTPException(404, "Employee not found")
    emp.face_encoding = data.face_encoding
    await db.commit()
    await db.refresh(emp)
    return EmployeeResponse.model_validate(emp)


@router.get("/employees/{employee_id}/face")
async def employee_get_face(employee_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Employee).join(Location).where(Employee.id == employee_id, Location.organization_id == org_id)
    )
    emp = result.scalar_one_or_none()
    if not emp:
        raise HTTPException(404, "Employee not found")
    return {"employee_id": emp.id, "face_encoding": emp.face_encoding}


@router.delete("/employees/{employee_id}", status_code=204)
async def delete_employee(employee_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(
        select(Employee).join(Location).where(Employee.id == employee_id, Location.organization_id == org_id)
    )
    emp = result.scalar_one_or_none()
    if not emp:
        raise HTTPException(404, "Employee not found")
    await db.delete(emp)
    await db.commit()


class TagMatchRequest(BaseModel):
    location_id: str
    tags: list[str]


@router.post("/tariffs/match", response_model=list[TariffResponse])
async def match_tariffs_by_tags(data: TagMatchRequest, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, data.location_id, org_id)
    result = await db.execute(
        select(Tariff).where(Tariff.location_id == data.location_id, Tariff.is_active == True)
    )
    matched = []
    for t in result.scalars().all():
        if not t.detection_tags:
            continue
        try:
            tariff_tags = json.loads(t.detection_tags)
        except (json.JSONDecodeError, TypeError):
            continue
        if not tariff_tags:
            continue
        detected_lower = {tag.lower().strip() for tag in data.tags}
        if all(tag.lower().strip() in detected_lower for tag in tariff_tags):
            matched.append(t)
    return [_parse_tariff(t) for t in matched]


# ─── База клиентов ─────────────────────────────────────────────────────────


@router.get("/clients")
async def list_clients(search: str | None = None, location_id: str | None = None,
                       auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    q = select(Client)
    if search:
        q = q.where(
            Client.plate_number.ilike(f"%{search}%") |
            Client.full_name.ilike(f"%{search}%") |
            Client.phone.ilike(f"%{search}%")
        )
    if location_id:
        q = q.where(Client.id.in_(select(Visit.client_id).where(Visit.location_id == location_id)))
    q = q.order_by(Client.last_seen.desc().nullslast()).limit(50)
    result = await db.execute(q)
    return [ClientResponse.model_validate(c) for c in result.scalars().all()]


@router.get("/clients/{client_id}", response_model=ClientResponse)
async def get_client(client_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(select(Client).where(Client.id == client_id))
    client = result.scalar_one_or_none()
    if not client:
        raise HTTPException(404, "Client not found")
    return ClientResponse.model_validate(client)


@router.patch("/clients/{client_id}", response_model=ClientResponse)
async def update_client(client_id: str, data: ClientUpdate,
                        auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(select(Client).where(Client.id == client_id))
    client = result.scalar_one_or_none()
    if not client:
        raise HTTPException(404, "Client not found")
    if data.full_name is not None:
        client.full_name = data.full_name
    if data.phone is not None:
        client.phone = data.phone
    if data.notes is not None:
        client.notes = data.notes
    await db.commit()
    await db.refresh(client)
    return ClientResponse.model_validate(client)


@router.get("/clients/{client_id}/visits")
async def get_client_visits(client_id: str, location_id: str | None = None,
                             auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    result = await db.execute(select(Client).where(Client.id == client_id))
    client = result.scalar_one_or_none()
    if not client:
        raise HTTPException(404, "Client not found")
    q = select(Visit).where(Visit.plate_number == client.plate_number)
    if location_id:
        q = q.where(Visit.location_id == location_id)
    q = q.order_by(Visit.entered_at.desc()).limit(50)
    visits = await db.execute(q)
    return [VisitResponse.model_validate(v) for v in visits.scalars().all()]


# ─── Super Admin: управление организациями ────────────────────────────────

class SuperOrgCreate(BaseModel):
    name: str
    slug: str
    admin_email: str
    admin_password: str
    admin_full_name: str = ""


@router.get("/super/organizations", response_model=list[OrganizationResponse])
async def super_list_orgs(auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, _ = auth
    if user.role != "super_admin":
        raise HTTPException(403, "Only super_admin")
    result = await db.execute(select(Organization))
    return [OrganizationResponse.model_validate(o) for o in result.scalars().all()]


@router.post("/super/organizations")
async def super_create_org(data: SuperOrgCreate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, _ = auth
    if user.role != "super_admin":
        raise HTTPException(403, "Only super_admin")
    existing = await db.execute(select(Organization).where(Organization.slug == data.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Slug already taken")
    org = Organization(name=data.name, slug=data.slug)
    db.add(org)
    await db.flush()
    existing_user = await db.execute(select(User).where(User.email == data.admin_email))
    if existing_user.scalar_one_or_none():
        raise HTTPException(400, "Email already in use")
    admin = User(
        organization_id=org.id,
        email=data.admin_email,
        hashed_password=hash_password(data.admin_password),
        full_name=data.admin_full_name or data.name,
        role="admin",
    )
    db.add(admin)
    await db.commit()
    await db.refresh(org)
    return {"id": org.id, "name": org.name, "slug": org.slug, "admin_email": data.admin_email}


@router.get("/payroll")
async def payroll(location_id: str, date_from: date, date_to: date,
                  auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    await _verify_location(db, location_id, org_id)
    employees = await db.execute(
        select(Employee).where(Employee.location_id == location_id, Employee.is_active == True)
    )
    result = []
    for emp in employees.scalars().all():
        visits = await db.execute(
            select(func.count(Visit.id), func.coalesce(func.sum(Visit.tariff_price), 0))
            .where(
                Visit.location_id == location_id,
                Visit.employee_id == emp.id,
                Visit.status.in_([VisitStatus.completed, VisitStatus.exited]),
                func.date(Visit.entered_at) >= date_from,
                func.date(Visit.entered_at) <= date_to,
            )
        )
        cnt, rev = visits.one()
        rev = rev or 0
        if emp.payment_type == "fixed":
            salary = emp.fixed_salary or 0
        elif emp.payment_type == "mixed":
            salary = (emp.fixed_salary or 0) + rev * (emp.payment_value or 0) / 100
        else:
            salary = rev * (emp.payment_value or 0) / 100
        result.append({
            "employee_id": emp.id,
            "full_name": emp.full_name,
            "payment_type": emp.payment_type,
            "payment_value": emp.payment_value,
            "fixed_salary": emp.fixed_salary or 0,
            "visits": cnt,
            "revenue": rev,
            "salary": round(salary, 2),
        })
    result.sort(key=lambda x: -x["salary"])
    return result


@router.get("/reports/export")
async def export_visits(location_id: str, days: int = 7,
                        auth: tuple[User, str] = Depends(get_current_org),
                        db: AsyncSession = Depends(get_db)):
    user, org_id = auth
    loc = await _verify_location(db, location_id, org_id)
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Визиты"
    ws.append(["ID", "Номер", "Камера", "Тариф", "Цена", "Сотрудник", "Статус", "Въезд", "Выезд", "Клиент", "Телефон"])
    start_date = date.today() - timedelta(days=days)
    result = await db.execute(
        select(Visit, Tariff, Employee, Client)
        .outerjoin(Tariff, Visit.tariff_id == Tariff.id)
        .outerjoin(Employee, Visit.employee_id == Employee.id)
        .outerjoin(Client, Visit.client_id == Client.id)
        .where(Visit.location_id == location_id, Visit.entered_at >= start_date)
        .order_by(Visit.entered_at.desc())
    )
    rows = result.all()
    for v, t, e, c in rows:
        ws.append([
            v.id[:8], v.plate_number, v.post_number or "",
            t.code if t else "", t.price if t else 0,
            e.full_name if e else "", v.status.value,
            v.entered_at.strftime("%d.%m.%Y %H:%M") if v.entered_at else "",
            v.exited_at.strftime("%d.%m.%Y %H:%M") if v.exited_at else "",
            c.full_name if c else "", c.phone if c else "",
        ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f"visits_{location_id}_{date.today()}.xlsx"
    return StreamingResponse(
        buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.patch("/super/organizations/{org_id}")
async def super_update_org(org_id: str, data: OrganizationUpdate, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, _ = auth
    if user.role != "super_admin":
        raise HTTPException(403, "Only super_admin")
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(404, "Organization not found")
    if data.name is not None:
        org.name = data.name
    if data.slug is not None:
        org.slug = data.slug
    if data.address is not None:
        org.address = data.address
    if data.phone is not None:
        org.phone = data.phone
    if data.is_active is not None:
        org.is_active = data.is_active
    await db.commit()
    await db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.delete("/super/organizations/{org_id}", status_code=204)
async def super_delete_org(org_id: str, auth: tuple[User, str] = Depends(get_current_org), db: AsyncSession = Depends(get_db)):
    user, _ = auth
    if user.role != "super_admin":
        raise HTTPException(403, "Only super_admin")
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(404, "Organization not found")
    await db.delete(org)
    await db.commit()


# ─── MJPEG stream ────────────────────────────────────────────────────────────

@router.get("/cameras/{camera_id}/stream")
async def camera_mjpeg_stream(camera_id: str):
    from fastapi.responses import StreamingResponse
    import cv2
    import asyncio

    from app.database import async_session
    from app.models.camera import Camera
    from sqlalchemy import select

    async with async_session() as db:
        result = await db.execute(select(Camera).where(Camera.id == camera_id, Camera.is_active == True))
        cam = result.scalar_one_or_none()
    if not cam or not cam.rtsp_url:
        raise HTTPException(404, "Camera not found or no RTSP URL")

    cap = cv2.VideoCapture(cam.rtsp_url)
    if not cap.isOpened():
        raise HTTPException(502, "Cannot open RTSP stream")

    async def generate():
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                ret, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 65])
                if not ret:
                    continue
                yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n'
                await asyncio.sleep(0.05)
        finally:
            cap.release()

    return StreamingResponse(generate(), media_type="multipart/x-mixed-replace; boundary=frame",
                             headers={"Cache-Control": "no-cache", "Pragma": "no-cache"})


# ─── Auto-update from edge agent ──────────────────────────────────────────────

class EdgeVisitUpdate(BaseModel):
    location_id: str
    plate_number: str
    session_id: str | None = None
    tariff_code: str | None = None
    employee_id: str | None = None
    status: str | None = None
    exited_at: datetime | None = None
    tags: list[str] | None = None


@router.post("/visits/auto-update")
async def auto_update_visit(data: EdgeVisitUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Visit).where(
            Visit.location_id == data.location_id,
            Visit.plate_number == data.plate_number,
            Visit.status.not_in([VisitStatus.completed, VisitStatus.exited]),
        ).order_by(Visit.entered_at.desc()).limit(1)
    )
    visit = result.scalar_one_or_none()
    if not visit and data.status == "exited":
        result = await db.execute(
            select(Visit).where(
                Visit.location_id == data.location_id,
                Visit.plate_number == data.plate_number,
            ).order_by(Visit.entered_at.desc()).limit(1)
        )
        visit = result.scalar_one_or_none()
    if not visit:
        raise HTTPException(404, "No active visit found for this plate")

    if data.tariff_code:
        result = await db.execute(
            select(Tariff).where(Tariff.code == data.tariff_code, Tariff.location_id == visit.location_id)
        )
        tariff = result.scalar_one_or_none()
        if tariff:
            visit.tariff_code = tariff.code
            visit.tariff_price = tariff.price
            visit.tariff_id = tariff.id

    if data.employee_id:
        visit.employee_id = data.employee_id

    if data.status:
        new_status = VisitStatus(data.status)
        visit.status = new_status
        if new_status == VisitStatus.exited or new_status == VisitStatus.completed:
            visit.exited_at = data.exited_at or datetime.now(timezone.utc)

    if data.tags:
        result = await db.execute(
            select(Tariff).where(Tariff.location_id == visit.location_id, Tariff.is_active == True)
        )
        matched_tariff = None
        best_match = 0
        for t in result.scalars().all():
            if not t.detection_tags:
                continue
            try:
                tariff_tags = set(json.loads(t.detection_tags))
            except (json.JSONDecodeError, TypeError):
                continue
            detected = {tag.lower().strip() for tag in data.tags}
            match_count = sum(1 for tag in tariff_tags if tag.lower().strip() in detected)
            if match_count > best_match and match_count == len(tariff_tags):
                best_match = match_count
                matched_tariff = t
        if matched_tariff:
            visit.tariff_code = matched_tariff.code
            visit.tariff_price = matched_tariff.price
            visit.tariff_id = matched_tariff.id

    await db.commit()
    await db.refresh(visit)
    return VisitResponse.model_validate(visit)
