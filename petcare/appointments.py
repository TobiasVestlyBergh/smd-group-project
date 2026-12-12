"""Module 4: Vet Appointments (owner: Daniela)"""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import ForeignKey, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session

router = APIRouter(prefix="/api/appointments", tags=["appointments"])

SessionDep = Annotated[Session, Depends(get_session)]


CENT = Decimal("0.01")


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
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
    if cost < 0:
        raise ValueError("the cost can't be negative")
    cents = cost * 100
    if cents != int(cents):
        raise ValueError("the cost can't have a fraction of a cent")
    return int(cents)


def from_cents(cents: int | None) -> Decimal | None:
    if cents is None:
        return None
    return (Decimal(cents) / 100).quantize(CENT)


def upcoming(appointments: list[Appointment], now: datetime) -> list[Appointment]:
    return [
        appointment for appointment in appointments if appointment.scheduled_at >= now
    ]


def to_out(appointment: Appointment) -> AppointmentOut:
    return AppointmentOut(
        id=appointment.id,
        pet_id=appointment.pet_id,
        scheduled_at=appointment.scheduled_at,
        vet_name=appointment.vet_name,
        reason=appointment.reason,
        cost=from_cents(appointment.cost_cents),
    )


class PetCosts(BaseModel):
    pet_id: int
    appointments: int
    total: Decimal


def costs_by_pet(appointments: list[Appointment]) -> list[PetCosts]:
    counts: dict[int, int] = {}
    totals: dict[int, int] = {}
    for appointment in appointments:
        pet_id = appointment.pet_id
        counts[pet_id] = counts.get(pet_id, 0) + 1
        totals[pet_id] = totals.get(pet_id, 0) + (appointment.cost_cents or 0)
    return [
        PetCosts(
            pet_id=pet_id, appointments=counts[pet_id], total=from_cents(totals[pet_id])
        )
        for pet_id in sorted(counts)
    ]


def check_pet_exists(session: Session, pet_id: int) -> None:
    # Pet is imported here and not at the top of the file: pets.py already
    # imports this module, so importing it at the top would be circular.
    from petcare.pets import Pet

    if session.get(Pet, pet_id) is None:
        raise HTTPException(404, "Pet not found")


@router.post("/", status_code=201)
def create_appointment(new: NewAppointment, session: SessionDep) -> AppointmentOut:
    try:
        cost_cents = to_cents(new.cost)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    check_pet_exists(session, new.pet_id)
    appointment = Appointment(
        pet_id=new.pet_id,
        scheduled_at=new.scheduled_at,
        vet_name=new.vet_name,
        reason=new.reason,
        cost_cents=cost_cents,
    )
    session.add(appointment)
    session.commit()
    session.refresh(appointment)
    return to_out(appointment)


@router.get("/")
def list_appointments(
    session: SessionDep, pet_id: int | None = None
) -> list[AppointmentOut]:
    query = select(Appointment).order_by(Appointment.scheduled_at)
    if pet_id is not None:
        query = query.where(Appointment.pet_id == pet_id)
    appointments = session.scalars(query).all()
    return [to_out(appointment) for appointment in appointments]


@router.get("/costs")
def list_costs_by_pet(session: SessionDep) -> list[PetCosts]:
    appointments = session.scalars(select(Appointment)).all()
    return costs_by_pet(appointments)


@router.get("/upcoming")
def list_upcoming(
    session: SessionDep, pet_id: int | None = None
) -> list[AppointmentOut]:
    query = select(Appointment).order_by(Appointment.scheduled_at)
    if pet_id is not None:
        query = query.where(Appointment.pet_id == pet_id)
    appointments = session.scalars(query).all()
    later = upcoming(appointments, datetime.now())
    return [to_out(appointment) for appointment in later]


def find_appointment(session: Session, appointment_id: int) -> Appointment:
    appointment = session.get(Appointment, appointment_id)
    if appointment is None:
        raise HTTPException(404, "Appointment not found")
    return appointment


@router.get("/{appointment_id}")
def get_appointment(appointment_id: int, session: SessionDep) -> AppointmentOut:
    return to_out(find_appointment(session, appointment_id))


@router.put("/{appointment_id}")
def update_appointment(
    appointment_id: int, new: NewAppointment, session: SessionDep
) -> AppointmentOut:
    appointment = find_appointment(session, appointment_id)
    try:
        cost_cents = to_cents(new.cost)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    check_pet_exists(session, new.pet_id)
    appointment.pet_id = new.pet_id
    appointment.scheduled_at = new.scheduled_at
    appointment.vet_name = new.vet_name
    appointment.reason = new.reason
    appointment.cost_cents = cost_cents
    session.commit()
    session.refresh(appointment)
    return to_out(appointment)


@router.delete("/{appointment_id}", status_code=204)
def delete_appointment(appointment_id: int, session: SessionDep) -> None:
    appointment = find_appointment(session, appointment_id)
    session.delete(appointment)
    session.commit()
