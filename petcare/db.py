"""Shared database setup for PetCare.

All modules share one database, chosen by DATABASE_URL: SQLite (petcare.db)
by default and in the tests, PostgreSQL in Docker Compose. PostgreSQL URLs
must use the psycopg driver: postgresql+psycopg://user:password@host/db.
To create a table, make a class that inherits from Base.
To use the database in a route, add: db: Session = Depends(get_session)

Foreign keys are enforced: SQLite ignores them unless PRAGMA foreign_keys=ON
is run on every new connection, so enable_foreign_keys does that (only on
SQLite: PostgreSQL always enforces them and has no PRAGMA). A row that
points to a pet or owner that does not exist is then refused by the database
itself, as a second safety net behind the API's 404 checks.
"""

import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///petcare.db")


class Base(DeclarativeBase):
    pass


engine = create_engine(DATABASE_URL)


@event.listens_for(engine, "connect")
def enable_foreign_keys(dbapi_connection, connection_record):
    """Turn on foreign keys for each new SQLite connection."""
    if engine.dialect.name == "sqlite":
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine)


def get_session():
    """Open a database session and close it when the request is done."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
