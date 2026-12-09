"""Module 3: Vaccinations & Health Records (owner: Javi)."""

import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Date, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session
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


class HealthRecordRead(HealthRecordCreate):
    """What the API returns: a stored health record, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int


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

    if session.get(Pet, data.pet_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pet not found")

    return data.model_dump()


# --- Routes -----------------------------------------------------------------


@router.post("/", response_model=HealthRecordRead, status_code=status.HTTP_201_CREATED)
def create_health_record(data: HealthRecordCreate, session: SessionDep):
    record = HealthRecord(**check_health_record(data, session))
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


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
    return session.scalars(query).all()
