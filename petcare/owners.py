"""Module 2: Owners (owner: Reem)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from petcare.db import Base, get_session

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


# --- Routes -----------------------------------------------------------------


@router.post("/", response_model=OwnerRead, status_code=status.HTTP_201_CREATED)
def create_owner(data: OwnerCreate, db: SessionDep):
    if not data.name.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Name cannot be empty")
    if "@" not in data.email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email must contain @")
    owner = Owner(**data.model_dump())
    db.add(owner)
    db.commit()
    db.refresh(owner)
    return owner


@router.get("/", response_model=list[OwnerRead])
def list_owners(db: SessionDep):
    return db.scalars(select(Owner).order_by(Owner.id)).all()
