"""Module 3: Vaccinations & Health Records (owner: Javi)."""

import datetime

from sqlalchemy import Date, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from petcare.db import Base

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
