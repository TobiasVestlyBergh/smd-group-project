"""Module 5: Medications & Reminders (owner: Yosua)."""

from datetime import UTC, datetime, timedelta
from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session

SessionDep = Annotated[Session, Depends(get_session)]

router = APIRouter(prefix="/api/medications", tags=["medications"])

# --- Database table ---------------------------------------------------------


class Medication(Base):
    __tablename__ = "medications"

    id: Mapped[int] = mapped_column(primary_key=True)
    # TODO: make this a real foreign key to pets.id once we confirm the Pets table.
    pet_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(100))
    dosage: Mapped[str] = mapped_column(String(100))  # how much, e.g. "5 mg"
    frequency_hours: Mapped[int] = mapped_column(Integer)  # how often
    start_at: Mapped[datetime] = mapped_column(DateTime)  # first dose (UTC)
    end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


# --- Request / response schemas (plain types only) --------------------------


class MedicationCreate(BaseModel):
    pet_id: int
    name: str
    dosage: str
    frequency_hours: int
    start_at: datetime
    end_at: datetime | None = None
    notes: str | None = None


class MedicationRead(MedicationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ReminderRead(BaseModel):
    medication_id: int
    pet_id: int
    name: str
    dosage: str
    due_at: datetime


# --- Helpers ----------------------------------------------------------------


def to_naive_utc(value: datetime) -> datetime:
    """Store everything as naive UTC so SQLite comparisons stay consistent."""
    if value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def next_dose_after(med: Medication, now: datetime) -> datetime | None:
    """Next scheduled dose at or after `now`, or None if the course has ended.

    Doses fall on start_at, start_at + frequency, start_at + 2*frequency, ...
    The app only organises the schedule the owner entered; it does not decide
    any treatment.
    """
    if now <= med.start_at:
        due = med.start_at
    else:
        interval = timedelta(hours=med.frequency_hours)
        due = med.start_at + ceil((now - med.start_at) / interval) * interval
    if med.end_at is not None and due > med.end_at:
        return None
    return due


# --- Routes -----------------------------------------------------------------


@router.post("/", response_model=MedicationRead, status_code=status.HTTP_201_CREATED)
def create_medication(data: MedicationCreate, session: SessionDep):
    # Convert first, so naive and timezone-aware values can be compared.
    start_at = to_naive_utc(data.start_at)
    end_at = to_naive_utc(data.end_at) if data.end_at is not None else None

    # Business rules -> 400 (wrong shape is already answered with 422 by Pydantic).
    if data.pet_id <= 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "pet_id must be positive")
    if not data.name.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "name must not be empty")
    if not data.dosage.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "dosage must not be empty")
    if data.frequency_hours <= 0:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "frequency_hours must be greater than 0"
        )
    if end_at is not None and end_at <= start_at:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "end_at must be after start_at"
        )

    medication = Medication(
        pet_id=data.pet_id,
        name=data.name,
        dosage=data.dosage,
        frequency_hours=data.frequency_hours,
        start_at=start_at,
        end_at=end_at,
        notes=data.notes,
    )
    session.add(medication)
    session.commit()
    session.refresh(medication)
    return medication


@router.get("/", response_model=list[MedicationRead])
def list_medications(session: SessionDep, pet_id: int | None = None):
    query = select(Medication).order_by(Medication.start_at)
    if pet_id is not None:
        query = query.where(Medication.pet_id == pet_id)
    return session.scalars(query).all()


# Stretch goal: "help owners remember upcoming treatments".
@router.get("/reminders", response_model=list[ReminderRead])
def list_reminders(
    session: SessionDep, pet_id: int | None = None, within_hours: int = 24
):
    if within_hours < 1 or within_hours > 24 * 14:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "within_hours must be between 1 and 336"
        )

    now = utcnow()
    cutoff = now + timedelta(hours=within_hours)
    query = select(Medication)
    if pet_id is not None:
        query = query.where(Medication.pet_id == pet_id)

    reminders = []
    for med in session.scalars(query):
        due = next_dose_after(med, now)
        if due is not None and due <= cutoff:
            reminders.append(
                ReminderRead(
                    medication_id=med.id,
                    pet_id=med.pet_id,
                    name=med.name,
                    dosage=med.dosage,
                    due_at=due,
                )
            )
    return sorted(reminders, key=lambda r: r.due_at)
