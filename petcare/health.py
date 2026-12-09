"""Module 3: Vaccinations & Health Records (owner: Javi).

Money: whole cents in the database, Decimal in Python, decimal strings in the
API (for example "35.00"). Currency is EUR.

No double counting: `cost` is only for health expenses paid separately from a
vet appointment (for example a vaccine bought at a pharmacy, or a lab test
billed apart). If it was part of the appointment fee, leave `cost` empty,
because Vet Appointments already counts it.
"""

import datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import Date, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session
from petcare.health_reports import health_costs, next_vaccination_due
from petcare.pets import Pet

router = APIRouter(prefix="/api/health", tags=["health"])

SessionDep = Annotated[Session, Depends(get_session)]

# --- Database table ---------------------------------------------------------


class HealthRecord(Base):
    __tablename__ = "health_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    record_type: Mapped[str] = mapped_column(String(50))  # e.g. "vaccination"
    title: Mapped[str] = mapped_column(String(100))  # e.g. "Rabies vaccine"
    record_date: Mapped[datetime.date] = mapped_column(Date)
    next_due_date: Mapped[datetime.date | None] = mapped_column(Date, nullable=True)
    vet_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost_cents: Mapped[int | None] = mapped_column(nullable=True)  # EUR cents


# --- Request / response schemas ---------------------------------------------

RECORD_TYPES = ["vaccination", "checkup", "illness", "surgery"]


class HealthRecordCreate(BaseModel):
    """What the client sends to create a health record."""

    pet_id: int
    record_type: str
    title: str
    record_date: datetime.date
    next_due_date: datetime.date | None = None
    vet_name: str | None = None
    notes: str | None = None
    cost: str | None = None  # decimal string in EUR, e.g. "35.00"


class HealthRecordRead(BaseModel):
    """What the API returns: a stored health record, with its id."""

    id: int
    pet_id: int
    record_type: str
    title: str
    record_date: datetime.date
    next_due_date: datetime.date | None
    vet_name: str | None
    notes: str | None
    cost: str | None


def to_read(record: HealthRecord) -> HealthRecordRead:
    cost = None
    if record.cost_cents is not None:
        cost = cents_to_str(record.cost_cents)
    return HealthRecordRead(
        id=record.id,
        pet_id=record.pet_id,
        record_type=record.record_type,
        title=record.title,
        record_date=record.record_date,
        next_due_date=record.next_due_date,
        vet_name=record.vet_name,
        notes=record.notes,
        cost=cost,
    )


class HealthSummary(BaseModel):
    """Calculated result for one pet: costs for a month and year, next vaccine."""

    pet_id: int
    year: int
    month: int
    monthly_cost: str  # decimal string in EUR, e.g. "35.00"
    yearly_cost: str
    next_vaccination_due: datetime.date | None


# --- Money ------------------------------------------------------------------


MAX_COST = Decimal("100000.00")  # keeps the cents inside SQLite's integer range


def parse_cost_to_cents(value: str) -> int:
    """Turn a decimal string such as "35.00" into whole cents (never a float)."""
    try:
        amount = Decimal(value.strip())
        valid = amount.is_finite() and amount == amount.quantize(Decimal("0.01"))
    except InvalidOperation:
        valid = False
    if not valid:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "cost must be a decimal with at most 2 decimals, e.g. 35.00",
        )
    if amount < 0 or amount > MAX_COST:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "cost must be between 0.00 and 100000.00"
        )
    return int(amount * 100)


def cents_to_str(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f}"


# --- Checks -----------------------------------------------------------------


def check_health_record(data: HealthRecordCreate, session: Session) -> dict:
    """Check the business rules (400), then the pet (404).

    Returns the column values to store. Wrong shape is already answered with
    422 by Pydantic before this runs.
    """
    if data.record_type not in RECORD_TYPES:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"record_type must be one of: {', '.join(RECORD_TYPES)}",
        )
    if not data.title.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Title cannot be empty")
    if data.next_due_date is not None and data.next_due_date <= data.record_date:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "next_due_date must be after record_date"
        )
    cost_cents = None
    if data.cost is not None:
        cost_cents = parse_cost_to_cents(data.cost)

    if session.get(Pet, data.pet_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pet not found")

    values = data.model_dump(exclude={"cost"})
    values["cost_cents"] = cost_cents
    return values


def find_record(session: Session, record_id: int) -> HealthRecord:
    """Return the health record with this id, or answer 404."""
    record = session.get(HealthRecord, record_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Health record not found")
    return record


# --- Routes -----------------------------------------------------------------


@router.post("/", response_model=HealthRecordRead, status_code=status.HTTP_201_CREATED)
def create_health_record(data: HealthRecordCreate, session: SessionDep):
    record = HealthRecord(**check_health_record(data, session))
    session.add(record)
    session.commit()
    session.refresh(record)
    return to_read(record)


@router.get("/", response_model=list[HealthRecordRead])
def list_health_records(
    session: SessionDep,
    pet_id: int | None = None,
    record_type: str | None = None,
):
    query = select(HealthRecord).order_by(HealthRecord.record_date)
    if pet_id is not None:
        query = query.where(HealthRecord.pet_id == pet_id)
    if record_type is not None:
        query = query.where(HealthRecord.record_type == record_type)
    return [to_read(record) for record in session.scalars(query)]


# "/summary" must stay above "/{record_id}", or FastAPI reads "summary" as an id.
@router.get("/summary", response_model=HealthSummary)
def get_health_summary(pet_id: int, year: int, month: int, session: SessionDep):
    if month < 1 or month > 12:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "month must be between 1 and 12"
        )
    if session.get(Pet, pet_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pet not found")

    records = list(
        session.scalars(select(HealthRecord).where(HealthRecord.pet_id == pet_id))
    )
    monthly_cents, yearly_cents = health_costs(records, year, month)
    return HealthSummary(
        pet_id=pet_id,
        year=year,
        month=month,
        monthly_cost=cents_to_str(monthly_cents),
        yearly_cost=cents_to_str(yearly_cents),
        next_vaccination_due=next_vaccination_due(records, datetime.date.today()),
    )


@router.get("/{record_id}", response_model=HealthRecordRead)
def get_health_record(record_id: int, session: SessionDep):
    return to_read(find_record(session, record_id))


@router.put("/{record_id}", response_model=HealthRecordRead)
def update_health_record(record_id: int, data: HealthRecordCreate, session: SessionDep):
    record = find_record(session, record_id)
    for field, value in check_health_record(data, session).items():
        setattr(record, field, value)
    session.commit()
    session.refresh(record)
    return to_read(record)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_health_record(record_id: int, session: SessionDep):
    session.delete(find_record(session, record_id))
    session.commit()
