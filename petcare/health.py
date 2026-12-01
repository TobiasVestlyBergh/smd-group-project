"""Module 3: Vaccinations & Health Records (owner: Javi)."""

import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Date, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session

router = APIRouter(prefix="/api/health", tags=["health"])

SessionDep = Annotated[Session, Depends(get_session)]

# --- Database table ---------------------------------------------------------


class HealthRecord(Base):
    __tablename__ = "health_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    # TODO: once Tobias's pets table is merged, make this a real foreign key:
    #   pet_id: Mapped[int] = mapped_column(ForeignKey("pets.id"), index=True)
    pet_id: Mapped[int] = mapped_column(Integer, index=True)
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


# --- Routes -----------------------------------------------------------------


@router.post("/", response_model=HealthRecordRead, status_code=status.HTTP_201_CREATED)
def create_health_record(data: HealthRecordCreate, session: SessionDep):
    if data.record_type not in RECORD_TYPES:
        raise HTTPException(
            400, f"record_type must be one of: {', '.join(RECORD_TYPES)}"
        )

    if data.title == "":
        raise HTTPException(400, "Title cannot be empty")

    if data.next_due_date is not None and data.next_due_date <= data.record_date:
        raise HTTPException(400, "next_due_date must be after record_date")

    record = HealthRecord(**data.model_dump())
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
