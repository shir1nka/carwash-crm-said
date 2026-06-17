import uuid
from datetime import datetime
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, func, Text, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from app.database import Base


class VisitStatus(str, enum.Enum):
    entered = "entered"
    at_post = "at_post"
    washing = "washing"
    completed = "completed"
    exited = "exited"


class Visit(Base):
    __tablename__ = "visits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    location_id: Mapped[str] = mapped_column(String(36), ForeignKey("locations.id"), nullable=False)
    client_id: Mapped[str] = mapped_column(String(36), ForeignKey("clients.id"), nullable=True)
    tariff_id: Mapped[str] = mapped_column(String(36), ForeignKey("tariffs.id"), nullable=True)
    plate_number: Mapped[str] = mapped_column(String(50), nullable=False)
    car_model: Mapped[str] = mapped_column(String(255), nullable=True)
    tariff_code: Mapped[str] = mapped_column(String(20), nullable=True)
    tariff_price: Mapped[float] = mapped_column(Float, default=0.0)
    employee_id: Mapped[str] = mapped_column(String(36), ForeignKey("employees.id"), nullable=True)
    status: Mapped[VisitStatus] = mapped_column(SAEnum(VisitStatus), default=VisitStatus.entered)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=True)
    post_number: Mapped[int] = mapped_column(Integer, default=1)
    plate_photo: Mapped[str] = mapped_column(Text, nullable=True)
    session_id: Mapped[str] = mapped_column(String(50), nullable=True)
    entered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    exited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    location = relationship("Location", back_populates="visits")
