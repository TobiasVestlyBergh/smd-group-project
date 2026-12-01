"""Module 1: Pet Profiles (owner: Tobias)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session
from petcare.owners import Owner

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
