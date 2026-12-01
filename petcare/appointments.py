"""Module 4: Vet Appointments (owner: Daniela)"""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy.orm import Mapped, mapped_column

from petcare.db import Base

CENT = Decimal("0.01")


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    # TODO: when Tobias's pets table is merged, make this a foreign key to pets.id
    pet_id: Mapped[int]
    scheduled_at: Mapped[datetime]
    vet_name: Mapped[str]
    reason: Mapped[str]
    cost_cents: Mapped[int | None]


class NewAppointment(BaseModel):
    pet_id: int
    scheduled_at: datetime
    vet_name: str
    reason: str
    cost: Decimal | None = None


class AppointmentOut(BaseModel):
    id: int
    pet_id: int
    scheduled_at: datetime
    vet_name: str
    reason: str
    cost: Decimal | None


def to_cents(cost: Decimal | None) -> int | None:
    if cost is None:
        return None
    return int(cost * 100)


def from_cents(cents: int | None) -> Decimal | None:
    if cents is None:
        return None
    return (Decimal(cents) / 100).quantize(CENT)


def to_out(appointment: Appointment) -> AppointmentOut:
    return AppointmentOut(
        id=appointment.id,
        pet_id=appointment.pet_id,
        scheduled_at=appointment.scheduled_at,
        vet_name=appointment.vet_name,
        reason=appointment.reason,
        cost=from_cents(appointment.cost_cents),
    )
