"""Module 1: Pet Profiles (owner: Tobias)."""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.appointments import Appointment, from_cents
from petcare.db import Base, get_session
from petcare.owners import Owner
from petcare.pet_reports import calculate_vet_costs

router = APIRouter(prefix="/api/pets", tags=["pets"])

SessionDep = Annotated[Session, Depends(get_session)]


# --- Database table ---------------------------------------------------------


class Pet(Base):
    __tablename__ = "pets"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    age: Mapped[int]
    breed: Mapped[str] = mapped_column(String(100))
    owner_id: Mapped[int] = mapped_column(ForeignKey("owners.id"))


# --- Request / response schemas ---------------------------------------------


class PetCreate(BaseModel):
    """What the client sends to create a pet."""

    name: str
    age: int
    breed: str
    owner_id: int


class PetRead(PetCreate):
    """What the API returns: a stored pet, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int


class PetVetCosts(BaseModel):
    pet_id: int
    year: int
    month: int
    monthly_cost: Decimal
    yearly_cost: Decimal


# --- Routes -----------------------------------------------------------------


@router.post("/", response_model=PetRead, status_code=status.HTTP_201_CREATED)
def create_pet(data: PetCreate, db: SessionDep):
    if data.age < 0:
        raise HTTPException(400, "Age cannot be negative")

    if data.name == "":
        raise HTTPException(400, "Name cannot be empty")

    if db.get(Owner, data.owner_id) is None:
        raise HTTPException(404, "Owner not found")

    pet = Pet(**data.model_dump())
    db.add(pet)
    db.commit()
    db.refresh(pet)
    return pet


@router.get("/", response_model=list[PetRead])
def list_pets(db: SessionDep):
    return db.scalars(select(Pet).order_by(Pet.id)).all()


@router.get("/{pet_id}", response_model=PetRead)
def get_pet(pet_id: int, db: SessionDep):
    pet = db.get(Pet, pet_id)

    if pet is None:
        raise HTTPException(404, "Pet not found")

    return pet


@router.put("/{pet_id}", response_model=PetRead)
def update_pet(pet_id: int, data: PetCreate, db: SessionDep):
    pet = db.get(Pet, pet_id)

    if pet is None:
        raise HTTPException(404, "Pet not found")

    if data.age < 0:
        raise HTTPException(400, "Age cannot be negative")

    if data.name == "":
        raise HTTPException(400, "Name cannot be empty")

    if db.get(Owner, data.owner_id) is None:
        raise HTTPException(404, "Owner not found")

    pet.name = data.name
    pet.age = data.age
    pet.breed = data.breed
    pet.owner_id = data.owner_id

    db.commit()
    db.refresh(pet)
    return pet


@router.delete("/{pet_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_pet(pet_id: int, db: SessionDep):
    from petcare.appointments import Appointment
    from petcare.health import HealthRecord
    from petcare.medications import Medication

    pet = db.get(Pet, pet_id)

    if pet is None:
        raise HTTPException(404, "Pet not found")

    appointments = db.scalars(
        select(Appointment).where(Appointment.pet_id == pet_id)
    ).all()

    health_records = db.scalars(
        select(HealthRecord).where(HealthRecord.pet_id == pet_id)
    ).all()

    medications = db.scalars(
        select(Medication).where(Medication.pet_id == pet_id)
    ).all()

    if appointments or health_records or medications:
        raise HTTPException(400, "Pet has existing records")

    db.delete(pet)
    db.commit()


@router.get("/{pet_id}/vet-costs", response_model=PetVetCosts)
def get_pet_vet_costs(pet_id: int, year: int, month: int, db: SessionDep):
    if db.get(Pet, pet_id) is None:
        raise HTTPException(404, "Pet not found")

    if month < 1 or month > 12:
        raise HTTPException(400, "Month must be between 1 and 12")

    appointments = db.scalars(
        select(Appointment).where(Appointment.pet_id == pet_id)
    ).all()

    monthly_cents, yearly_cents = calculate_vet_costs(list(appointments), year, month)

    return PetVetCosts(
        pet_id=pet_id,
        year=year,
        month=month,
        monthly_cost=from_cents(monthly_cents),
        yearly_cost=from_cents(yearly_cents),
    )


class PetExpenses(BaseModel):
    pet_id: int
    year: int
    month: int
    monthly_vet: Decimal
    yearly_vet: Decimal
    monthly_health: Decimal
    yearly_health: Decimal
    monthly_medications: Decimal
    yearly_medications: Decimal
    monthly_total: Decimal
    yearly_total: Decimal


@router.get("/{pet_id}/expenses", response_model=PetExpenses)
def get_pet_expenses(pet_id: int, year: int, month: int, db: SessionDep):
    from petcare.health import get_health_summary
    from petcare.medications import medication_costs

    if year < 2000 or year > 2100:
        raise HTTPException(400, "Year must be between 2000 and 2100")

    vet = get_pet_vet_costs(pet_id, year, month, db)
    health = get_health_summary(pet_id, year, month, db)

    monthly_medications = Decimal(medication_costs(db, pet_id, year, month).total)
    yearly_medications = Decimal(medication_costs(db, pet_id, year).total)

    monthly_health = Decimal(health.monthly_cost)
    yearly_health = Decimal(health.yearly_cost)

    return PetExpenses(
        pet_id=pet_id,
        year=year,
        month=month,
        monthly_vet=vet.monthly_cost,
        yearly_vet=vet.yearly_cost,
        monthly_health=monthly_health,
        yearly_health=yearly_health,
        monthly_medications=monthly_medications,
        yearly_medications=yearly_medications,
        monthly_total=(vet.monthly_cost + monthly_health + monthly_medications),
        yearly_total=(vet.yearly_cost + yearly_health + yearly_medications),
    )
