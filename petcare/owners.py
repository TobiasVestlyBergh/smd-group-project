"""Module 2: Owners (owner: Reem)."""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.appointments import Appointment, from_cents
from petcare.db import Base, get_session
from petcare.owner_reports import count_pets_and_costs

router = APIRouter(prefix="/api/owners", tags=["owners"])

# One database session per request, closed when the response is sent.
SessionDep = Annotated[Session, Depends(get_session)]


# --- Database table ---------------------------------------------------------


class Owner(Base):
    """A person responsible for one or more pets.

    Each pet has exactly one owner: the link is the column owner_id in the
    pets table (Pet Profiles), a foreign key to owners.id.
    """

    __tablename__ = "owners"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)


# --- Request / response schemas ---------------------------------------------


class OwnerCreate(BaseModel):
    """What the client sends to create an owner. Only the shape is checked here
    (422); the business rules are checked in create_owner (400)."""

    name: str
    email: str
    phone: str | None = None


class OwnerRead(OwnerCreate):
    """What the API returns: a stored owner, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int


class OwnerSummary(BaseModel):
    """What an owner's pets cost: the calculated result of the Owners module."""

    owner_id: int
    year: int | None
    pet_count: int
    total_spent: Decimal


# --- Routes -----------------------------------------------------------------


def check_owner_rules(data: OwnerCreate) -> None:
    """Stop with 400 if the owner breaks a business rule."""
    if not data.name.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Name cannot be empty")
    if "@" not in data.email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email must contain @")


def find_owner(db: Session, owner_id: int) -> Owner:
    """Return the owner, or stop with 404 if there is no owner with this id."""
    owner = db.get(Owner, owner_id)
    if owner is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Owner not found")
    return owner


@router.post("/", response_model=OwnerRead, status_code=status.HTTP_201_CREATED)
def create_owner(data: OwnerCreate, db: SessionDep):
    check_owner_rules(data)
    owner = Owner(**data.model_dump())
    db.add(owner)
    db.commit()
    db.refresh(owner)
    return owner


@router.get("/", response_model=list[OwnerRead])
def list_owners(db: SessionDep):
    return db.scalars(select(Owner).order_by(Owner.id)).all()


@router.get("/{owner_id}", response_model=OwnerRead)
def get_owner(owner_id: int, db: SessionDep):
    return find_owner(db, owner_id)


@router.put("/{owner_id}", response_model=OwnerRead)
def update_owner(owner_id: int, data: OwnerCreate, db: SessionDep):
    owner = find_owner(db, owner_id)
    check_owner_rules(data)
    owner.name = data.name
    owner.email = data.email
    owner.phone = data.phone
    db.commit()
    db.refresh(owner)
    return owner


@router.delete("/{owner_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_owner(owner_id: int, db: SessionDep):
    # Imported here, not at the top: pets.py already imports Owner from this file.
    from petcare.pets import Pet

    owner = find_owner(db, owner_id)
    has_pets = db.scalars(select(Pet).where(Pet.owner_id == owner_id)).first()
    if has_pets is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Owner still has pets")
    db.delete(owner)
    db.commit()


@router.get("/{owner_id}/summary", response_model=OwnerSummary)
def owner_summary(owner_id: int, db: SessionDep, year: int | None = None):
    # Imported here, not at the top: these modules import pets.py, which
    # already imports Owner from this file.
    from petcare.health import HealthRecord
    from petcare.medications import Medication
    from petcare.pets import Pet

    find_owner(db, owner_id)
    pet_ids = list(db.scalars(select(Pet.id).where(Pet.owner_id == owner_id)))
    appointments = list(
        db.scalars(select(Appointment).where(Appointment.pet_id.in_(pet_ids)))
    )
    health_records = list(
        db.scalars(select(HealthRecord).where(HealthRecord.pet_id.in_(pet_ids)))
    )
    medications = list(
        db.scalars(select(Medication).where(Medication.pet_id.in_(pet_ids)))
    )
    pet_count, total_cents = count_pets_and_costs(
        pet_ids, appointments, year, health_records, medications
    )
    return OwnerSummary(
        owner_id=owner_id,
        year=year,
        pet_count=pet_count,
        total_spent=from_cents(total_cents),
    )
