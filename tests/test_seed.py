"""Integration test: the sample data, read back through several modules' APIs."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from petcare.appointments import Appointment
from petcare.db import Base, get_session
from petcare.health import HealthRecord
from petcare.main import app
from petcare.medications import Medication
from petcare.owners import Owner
from petcare.pets import Pet
from petcare.seed import seed


@pytest.fixture()
def TestSession():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)


@pytest.fixture()
def client(TestSession):
    with TestSession() as session:
        assert seed(session) is True

    def override_get_session():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def ids_by_name(client, path):
    """Map name -> id, so the test does not depend on the ids' order."""
    return {item["name"]: item["id"] for item in client.get(path).json()}


def test_vet_costs_of_a_pet(client):
    luna = ids_by_name(client, "/api/pets/")["Luna"]
    response = client.get(f"/api/pets/{luna}/vet-costs?year=2026&month=12")
    assert response.status_code == 200
    # Appointments: 45.00 in November, 30.00 in December.
    assert response.json()["monthly_cost"] == "30.00"
    assert response.json()["yearly_cost"] == "75.00"


def test_health_summary_of_a_pet(client):
    luna = ids_by_name(client, "/api/pets/")["Luna"]
    response = client.get(f"/api/health/summary?pet_id={luna}&year=2026&month=12")
    assert response.status_code == 200
    # Only the pharmacy vaccine (35.00) counts: the rabies vaccine was
    # included in the appointment fee, so it has no cost of its own.
    assert response.json()["monthly_cost"] == "35.00"
    assert response.json()["yearly_cost"] == "35.00"
    assert response.json()["next_vaccination_due"] == "2027-06-02"


def test_health_summary_of_another_month(client):
    milo = ids_by_name(client, "/api/pets/")["Milo"]
    response = client.get(f"/api/health/summary?pet_id={milo}&year=2026&month=11")
    assert response.json()["monthly_cost"] == "50.00"
    assert response.json()["next_vaccination_due"] is None


def test_owner_summary(client):
    sofia = ids_by_name(client, "/api/owners/")["Sofia Garcia"]
    response = client.get(f"/api/owners/{sofia}/summary?year=2026")
    assert response.status_code == 200
    # Luna and Milo's appointments (45.00 + 80.00 + 30.00), health records
    # (35.00 + 50.00) and medications (12.90).
    assert response.json()["pet_count"] == 2
    assert response.json()["total_spent"] == "252.90"


def test_seed_twice_does_not_duplicate(TestSession):
    models = [Owner, Pet, Appointment, HealthRecord, Medication]

    def count_rows(session):
        return [session.scalar(select(func.count()).select_from(m)) for m in models]

    with TestSession() as session:
        assert seed(session) is True
        first = count_rows(session)
        assert first == [2, 3, 4, 4, 2]

        assert seed(session) is False
        assert count_rows(session) == first
