"""Module 3: Vaccinations & Health Records (owner: Javi)."""

import datetime
from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import Date, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session

router = APIRouter(prefix="/api/health", tags=["health"])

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

RecordType = Literal["vaccination", "checkup", "illness", "surgery"]


class HealthRecordCreate(BaseModel):
    pet_id: int = Field(gt=0)
    record_type: RecordType
    title: str = Field(min_length=1, max_length=100)
    record_date: datetime.date
    next_due_date: datetime.date | None = None
    vet_name: str | None = Field(default=None, max_length=100)
    notes: str | None = None

    @model_validator(mode="after")
    def next_due_after_record_date(self):
        if self.next_due_date is not None and self.next_due_date <= self.record_date:
            raise ValueError("next_due_date must be after record_date")
        return self


class HealthRecordRead(HealthRecordCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


# --- Routes -----------------------------------------------------------------


@router.post("/", response_model=HealthRecordRead, status_code=status.HTTP_201_CREATED)
def create_health_record(data: HealthRecordCreate, db: Session = Depends(get_session)):
    record = HealthRecord(**data.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/", response_model=list[HealthRecordRead])
def list_health_records(
    pet_id: int | None = None,
    record_type: RecordType | None = None,
    db: Session = Depends(get_session),
):
    query = select(HealthRecord).order_by(HealthRecord.record_date)
    if pet_id is not None:
        query = query.where(HealthRecord.pet_id == pet_id)
    if record_type is not None:
        query = query.where(HealthRecord.record_type == record_type)
    return db.scalars(query).all()
