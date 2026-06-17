from pydantic import BaseModel, EmailStr
from datetime import datetime, date
from typing import Optional
from app.models.visit import VisitStatus


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class OrganizationCreate(BaseModel):
    name: str
    slug: str
    address: Optional[str] = None
    phone: Optional[str] = None


class OrganizationUpdate(BaseModel):
    name: Optional[str] = None
    slug: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None


class OrganizationResponse(BaseModel):
    id: str
    name: str
    slug: str
    address: Optional[str]
    phone: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class LocationCreate(BaseModel):
    name: str
    address: Optional[str] = None
    phone: Optional[str] = None
    post_count: int = 2


class LocationUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    post_count: Optional[int] = None
    is_active: Optional[bool] = None


class LocationResponse(BaseModel):
    id: str
    name: str
    address: Optional[str]
    phone: Optional[str]
    post_count: int
    is_active: bool

    class Config:
        from_attributes = True


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role: str = "admin"


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: Optional[str]
    role: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TariffCreate(BaseModel):
    code: str
    name: str
    description: Optional[str] = None
    price: float
    detection_tags: Optional[list[str]] = None


class TariffUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    detection_tags: Optional[list[str]] = None
    is_active: Optional[bool] = None


class TariffResponse(BaseModel):
    id: str
    code: str
    name: str
    description: Optional[str]
    price: float
    detection_tags: Optional[list[str]]
    is_active: bool

    class Config:
        from_attributes = True


class EmployeeCreate(BaseModel):
    full_name: str
    phone: Optional[str] = None
    payment_type: str = "percent"
    payment_value: float = 30.0
    fixed_salary: float = 0.0


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    payment_type: Optional[str] = None
    payment_value: Optional[float] = None
    fixed_salary: Optional[float] = None
    is_active: Optional[bool] = None


class EmployeeResponse(BaseModel):
    id: str
    full_name: str
    phone: Optional[str]
    payment_type: str
    payment_value: float
    fixed_salary: float
    face_encoding: Optional[str]
    is_active: bool

    class Config:
        from_attributes = True


class EmployeeFaceUpload(BaseModel):
    face_encoding: str


class VisitCreate(BaseModel):
    plate_number: str
    car_model: Optional[str] = None
    location_id: Optional[str] = None
    post_number: int = 1
    plate_photo: Optional[str] = None
    session_id: Optional[str] = None


class VisitUpdate(BaseModel):
    tariff_code: Optional[str] = None
    employee_id: Optional[str] = None
    status: Optional[VisitStatus] = None
    changed_by: Optional[str] = None


class AuditLogResponse(BaseModel):
    id: str
    visit_id: Optional[str]
    entity_type: str
    entity_id: Optional[str]
    field: Optional[str]
    old_value: Optional[str]
    new_value: Optional[str]
    changed_by: Optional[str]
    action: str
    created_at: datetime

    class Config:
        from_attributes = True


class VisitResponse(BaseModel):
    id: str
    location_id: str
    plate_number: str
    car_model: Optional[str]
    tariff_code: Optional[str]
    tariff_price: float
    employee_id: Optional[str]
    status: VisitStatus
    confidence_score: Optional[float]
    post_number: int
    entered_at: datetime
    exited_at: Optional[datetime]

    class Config:
        from_attributes = True


class ShiftResponse(BaseModel):
    id: str
    location_id: str
    date: date
    is_open: bool
    opened_at: Optional[datetime]
    closed_at: Optional[datetime]
    opened_by: str
    closed_by: Optional[str]

    class Config:
        from_attributes = True


class ShiftTodayResponse(BaseModel):
    shift: Optional[ShiftResponse]
    active_employees: list[str]
    total_visits: int
    total_revenue: float


class AttendanceLogResponse(BaseModel):
    id: str
    employee_id: str
    employee_name: Optional[str]
    event: str
    face_confidence: Optional[float]
    timestamp: datetime

    class Config:
        from_attributes = True


class CameraCreate(BaseModel):
    name: str
    rtsp_url: Optional[str] = None


class CameraUpdate(BaseModel):
    name: Optional[str] = None
    rtsp_url: Optional[str] = None
    stream_url: Optional[str] = None
    is_active: Optional[bool] = None


class CameraResponse(BaseModel):
    id: str
    location_id: str
    name: str
    rtsp_url: Optional[str]
    stream_url: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ClientResponse(BaseModel):
    id: str
    plate_number: str
    full_name: Optional[str]
    phone: Optional[str]
    notes: Optional[str]
    visit_count: int
    total_spent: float
    first_seen: Optional[datetime]
    last_seen: Optional[datetime]

    class Config:
        from_attributes = True


class ClientUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    notes: Optional[str] = None


class AttendanceRequest(BaseModel):
    employee_id: str
    location_id: str
    face_confidence: Optional[float] = None


class ShiftOpenRequest(BaseModel):
    location_id: str


class ShiftCloseRequest(BaseModel):
    location_id: str


class ReportQuery(BaseModel):
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    employee_id: Optional[str] = None
