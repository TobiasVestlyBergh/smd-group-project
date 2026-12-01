"""Module 5: Medications & Reminders (owner: Yosua)."""

from datetime import UTC, datetime, timedelta
from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import DateTime, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session

router = APIRouter(prefix="/api/medications", tags=["medications"])
SessionDep = Annotated[Session, Depends(get_session)]

# --- Database table ---------------------------------------------------------


class Medication(Base):
    __tablename__ = "medications"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Convention: foreign keys are named <thing>_id.
    # TODO: once Tobias's pets table is merged, make this a real foreign key:
    #   pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    pet_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(100))
    dosage: Mapped[str] = mapped_column(String(100))  # how much, e.g. "5 mg"
    frequency_hours: Mapped[int] = mapped_column(Integer)  # how often
    start_at: Mapped[datetime] = mapped_column(DateTime)  # first dose (UTC)
    end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


# --- Request / response schemas ---------------------------------------------


def _to_naive_utc(value: datetime | None) -> datetime | None:
    """Store everything as naive UTC so SQLite comparisons stay consistent."""
    if value is not None and value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


class MedicationCreate(BaseModel):
    pet_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    dosage: str = Field(min_length=1, max_length=100)
    frequency_hours: int = Field(gt=0, le=24 * 30)
    start_at: datetime
    end_at: datetime | None = None
    notes: str | None = None

    @field_validator("start_at", "end_at")
    @classmethod
    def normalise_datetime(cls, value: datetime | None) -> datetime | None:
        return _to_naive_utc(value)

    @model_validator(mode="after")
    def end_after_start(self):
        if self.end_at is not None and self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class MedicationRead(MedicationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ReminderRead(BaseModel):
    medication_id: int
    pet_id: int
    name: str
    dosage: str
    due_at: datetime


# --- Reminder logic ---------------------------------------------------------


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


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


# --- Routes -----------------------------------------------------------------


@router.post("/", response_model=MedicationRead, status_code=status.HTTP_201_CREATED)
def create_medication(data: MedicationCreate, db: SessionDep):
    medication = Medication(**data.model_dump())
    db.add(medication)
    db.commit()
    db.refresh(medication)
    return medication


@router.get("/", response_model=list[MedicationRead])
def list_medications(db: SessionDep, pet_id: int | None = None):
    query = select(Medication).order_by(Medication.start_at)
    if pet_id is not None:
        query = query.where(Medication.pet_id == pet_id)
    return db.scalars(query).all()


# Stretch goal: "help owners remember upcoming treatments".
@router.get("/reminders", response_model=list[ReminderRead])
def list_reminders(
    db: SessionDep,
    pet_id: int | None = None,
    within_hours: int = Query(24, ge=1, le=24 * 14),
):
    now = _utcnow()
    cutoff = now + timedelta(hours=within_hours)
    query = select(Medication)
    if pet_id is not None:
        query = query.where(Medication.pet_id == pet_id)

    reminders = []
    for med in db.scalars(query):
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
