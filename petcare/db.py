"""Shared database setup for PetCare.

All modules use the same SQLite database (petcare.db).
To create a table, make a class that inherits from Base.
To use the database in a route, add: db: Session = Depends(get_session)
"""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///petcare.db")


class Base(DeclarativeBase):
    pass


engine = create_engine(
    "sqlite:///petcare.db", connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(bind=engine)


def get_session():
    """Open a database session and close it when the request is done."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
