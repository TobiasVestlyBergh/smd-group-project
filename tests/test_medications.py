from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from petcare.db import Base, get_session
from petcare.main import app
from petcare.medications import Medication, next_dose_after


def utc(*args):
    """Naive UTC datetime, like the values the app stores."""
    return datetime(*args, tzinfo=UTC).replace(tzinfo=None)


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine)

    def override_get_session():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_session] = override_get_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def payload(**overrides):
    data = {
        "pet_id": 1,
        "name": "Amoxicillin",
        "dosage": "1 tablet",
        "frequency_hours": 12,
        "start_at": "2026-01-01T08:00:00",
    }
    data.update(overrides)
    return data


def test_create_and_list(client):
    response = client.post("/api/medications/", json=payload())
    assert response.status_code == 201
    assert response.json()["name"] == "Amoxicillin"

    listed = client.get("/api/medications/").json()
    assert len(listed) == 1


def test_list_filters_by_pet(client):
    client.post("/api/medications/", json=payload(pet_id=1))
    client.post("/api/medications/", json=payload(pet_id=2))
    assert len(client.get("/api/medications/?pet_id=2").json()) == 1


def test_business_rules_return_400(client):
    assert (
        client.post("/api/medications/", json=payload(frequency_hours=0)).status_code
        == 400
    )
    bad_dates = payload(end_at="2025-12-31T08:00:00")
    assert client.post("/api/medications/", json=bad_dates).status_code == 400
    assert client.post("/api/medications/", json=payload(name="  ")).status_code == 400


def test_wrong_shape_returns_422(client):
    assert (
        client.post(
            "/api/medications/", json=payload(frequency_hours="often")
        ).status_code
        == 422
    )
    missing = payload()
    del missing["name"]
    assert client.post("/api/medications/", json=missing).status_code == 422


def test_reminders_range_returns_400(client):
    assert client.get("/api/medications/reminders?within_hours=0").status_code == 400


def test_next_dose_calculation():
    med = Medication(
        pet_id=1,
        name="X",
        dosage="1",
        frequency_hours=12,
        start_at=utc(2026, 1, 1, 8),
    )
    assert next_dose_after(med, utc(2026, 1, 1, 9)) == utc(2026, 1, 1, 20)

    med.end_at = utc(2026, 1, 1, 10)
    assert next_dose_after(med, utc(2026, 1, 1, 9)) is None
