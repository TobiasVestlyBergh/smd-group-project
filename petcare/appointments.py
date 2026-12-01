"""Module 4: Vet Appointments (owner: Daniela)"""

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column

from petcare.db import Base


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    # TODO: when Tobias's pets table is merged, make this a foreign key to pets.id
    pet_id: Mapped[int]
    scheduled_at: Mapped[datetime]
    vet_name: Mapped[str]
    reason: Mapped[str]
    cost_cents: Mapped[int | None]
