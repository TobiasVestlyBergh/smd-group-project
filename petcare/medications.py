"""Module 5: Medications & Reminders (owner: Yosua).

Money: whole cents in the database, Decimal in Python, decimal strings in the
API (for example "12.50"). Currency is EUR.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session
from petcare.pets import Pet

SessionDep = Annotated[Session, Depends(get_session)]

router = APIRouter(prefix="/api/medications", tags=["medications"])

MAX_COST = Decimal("100000.00")


# --- Database table ---------------------------------------------------------


class Medication(Base):
    __tablename__ = "medications"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    dosage: Mapped[str] = mapped_column(String(100))  # how much, e.g. "5 mg"
    frequency_hours: Mapped[int] = mapped_column(Integer)  # how often
    start_at: Mapped[datetime] = mapped_column(DateTime)  # first dose (UTC)
    end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Purchase cost in whole cents (EUR) and the day it was bought.
    purchase_cost_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)


# --- Request / response schemas (plain types only) --------------------------


class MedicationCreate(BaseModel):
    pet_id: int
    name: str
    dosage: str
    frequency_hours: int
    start_at: datetime
    end_at: datetime | None = None
    notes: str | None = None
    purchase_cost: str | None = None  # decimal string in EUR, e.g. "12.50"
    purchase_date: date | None = None


class MedicationRead(BaseModel):
    id: int
    pet_id: int
    name: str
    dosage: str
    frequency_hours: int
    start_at: datetime
    end_at: datetime | None
    notes: str | None
    purchase_cost: str | None
    purchase_date: date | None


class ReminderRead(BaseModel):
    medication_id: int
    pet_id: int
    name: str
    dosage: str
    due_at: datetime


class CostReport(BaseModel):
    pet_id: int
    year: int
    month: int | None  # None means the whole year
    currency: str
    total: str  # decimal string, e.g. "19.75"
    count: int  # number of purchases counted


# --- Helpers ----------------------------------------------------------------


def to_naive_utc(value: datetime) -> datetime:
    """Store everything as naive UTC so SQLite comparisons stay consistent."""
    if value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def parse_cost_to_cents(value: str) -> int:
    """Turn a decimal string such as "12.50" into whole cents (never a float)."""
    try:
        amount = Decimal(value.strip())
        valid = amount.is_finite() and amount == amount.quantize(Decimal("0.01"))
    except InvalidOperation:
        valid = False
    if not valid:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "purchase_cost must be a decimal with at most 2 decimals, e.g. 12.50",
        )
    if amount < 0 or amount > MAX_COST:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "purchase_cost must be between 0.00 and 100000.00",
        )
    return int(amount * 100)


def cents_to_str(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f}"


def to_read(med: Medication) -> MedicationRead:
    cost = None
    if med.purchase_cost_cents is not None:
        cost = cents_to_str(med.purchase_cost_cents)
    return MedicationRead(
        id=med.id,
        pet_id=med.pet_id,
        name=med.name,
        dosage=med.dosage,
        frequency_hours=med.frequency_hours,
        start_at=med.start_at,
        end_at=med.end_at,
        notes=med.notes,
        purchase_cost=cost,
        purchase_date=med.purchase_date,
    )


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


def check_medication(data: MedicationCreate, session: Session) -> dict:
    """Check the business rules (400), then the pet (404).

    Returns the column values to store. Wrong shape is already answered with
    422 by Pydantic before this runs.
    """
    start_at = to_naive_utc(data.start_at)
    end_at = to_naive_utc(data.end_at) if data.end_at is not None else None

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

    cost_cents = None
    if data.purchase_cost is not None:
        cost_cents = parse_cost_to_cents(data.purchase_cost)
        if data.purchase_date is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "purchase_date is required when purchase_cost is given",
            )

    if session.get(Pet, data.pet_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pet not found")

    return {
        "pet_id": data.pet_id,
        "name": data.name,
        "dosage": data.dosage,
        "frequency_hours": data.frequency_hours,
        "start_at": start_at,
        "end_at": end_at,
        "notes": data.notes,
        "purchase_cost_cents": cost_cents,
        "purchase_date": data.purchase_date,
    }


def get_medication_or_404(session: Session, medication_id: int) -> Medication:
    medication = session.get(Medication, medication_id)
    if medication is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Medication not found")
    return medication


# --- Routes -----------------------------------------------------------------
# Fixed paths ("/reminders", later "/costs") must stay above "/{medication_id}".


@router.post("/", response_model=MedicationRead, status_code=status.HTTP_201_CREATED)
def create_medication(data: MedicationCreate, session: SessionDep):
    medication = Medication(**check_medication(data, session))
    session.add(medication)
    session.commit()
    session.refresh(medication)
    return to_read(medication)


@router.get("/", response_model=list[MedicationRead])
def list_medications(session: SessionDep, pet_id: int | None = None):
    query = select(Medication).order_by(Medication.start_at)
    if pet_id is not None:
        query = query.where(Medication.pet_id == pet_id)
    return [to_read(med) for med in session.scalars(query)]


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


@router.get("/costs", response_model=CostReport)
def medication_costs(
    session: SessionDep, pet_id: int, year: int, month: int | None = None
):
    """Purchase costs of one pet for a month, or for a whole year if no month."""
    if year < 2000 or year > 2100:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "year must be between 2000 and 2100"
        )
    if month is not None and not 1 <= month <= 12:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "month must be between 1 and 12"
        )
    if session.get(Pet, pet_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pet not found")

    start = date(year, month or 1, 1)
    if month is None or month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)

    query = select(Medication).where(
        Medication.pet_id == pet_id,
        Medication.purchase_cost_cents.is_not(None),
        Medication.purchase_date >= start,
        Medication.purchase_date < end,
    )
    medications = session.scalars(query).all()
    total_cents = sum(med.purchase_cost_cents for med in medications)
    return CostReport(
        pet_id=pet_id,
        year=year,
        month=month,
        currency="EUR",
        total=cents_to_str(total_cents),
        count=len(medications),
    )


@router.get("/{medication_id}", response_model=MedicationRead)
def get_medication(medication_id: int, session: SessionDep):
    return to_read(get_medication_or_404(session, medication_id))


@router.put("/{medication_id}", response_model=MedicationRead)
def update_medication(medication_id: int, data: MedicationCreate, session: SessionDep):
    medication = get_medication_or_404(session, medication_id)
    for field, value in check_medication(data, session).items():
        setattr(medication, field, value)
    session.commit()
    session.refresh(medication)
    return to_read(medication)


@router.delete("/{medication_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_medication(medication_id: int, session: SessionDep):
    session.delete(get_medication_or_404(session, medication_id))
    session.commit()
