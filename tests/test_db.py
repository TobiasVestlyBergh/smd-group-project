import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from petcare.db import engine


def test_shared_engine_has_foreign_keys_on():
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_shared_engine_refuses_a_missing_parent():
    # A temporary table on the shared engine: nothing is written to petcare.db.
    with engine.connect() as connection:
        connection.execute(text("CREATE TEMP TABLE parent (id INTEGER PRIMARY KEY)"))
        connection.execute(
            text(
                "CREATE TEMP TABLE child ("
                "id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parent(id))"
            )
        )
        with pytest.raises(IntegrityError):
            connection.execute(text("INSERT INTO child (parent_id) VALUES (999)"))
        connection.rollback()
