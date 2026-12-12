from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from petcare.appointments import Appointment
from petcare.db import Base, get_session
from petcare.health import HealthRecord
from petcare.main import app
from petcare.medications import Medication
from petcare.owner_reports import count_pets_and_costs


@pytest.fixture
def client():
    """A test client on a new, empty database in memory."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)

    def get_test_session():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = get_test_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def visit(pet_id, year, cost_cents):
    return Appointment(
        pet_id=pet_id,
        scheduled_at=datetime(year, 6, 1, tzinfo=UTC),
        cost_cents=cost_cents,
    )


# The calculation


def test_counts_the_pets_and_adds_their_costs():
    appointments = [visit(1, 2026, 4500), visit(2, 2026, 3000), visit(1, 2025, 1000)]
    assert count_pets_and_costs([1, 2], appointments) == (2, 8500)


def test_skips_appointments_without_a_cost():
    appointments = [visit(1, 2026, 4500), visit(1, 2026, None)]
    assert count_pets_and_costs([1], appointments) == (1, 4500)


def test_skips_the_pets_of_other_owners():
    appointments = [visit(1, 2026, 4500), visit(9, 2026, 9999)]
    assert count_pets_and_costs([1], appointments) == (1, 4500)


def test_only_counts_the_given_year():
    appointments = [visit(1, 2026, 4500), visit(1, 2025, 1000)]
    assert count_pets_and_costs([1], appointments, year=2026) == (1, 4500)


def test_an_owner_without_pets_costs_nothing():
    assert count_pets_and_costs([], []) == (0, 0)


# The endpoint


def add_owner(client, name):
    response = client.post(
        "/api/owners/", json={"name": name, "email": f"{name.lower()}@example.com"}
    )
    return response.json()["id"]


def add_pet(client, owner_id, name):
    response = client.post(
        "/api/pets/",
        json={"name": name, "age": 3, "breed": "Mixed", "owner_id": owner_id},
    )
    return response.json()["id"]


def add_appointment(client, pet_id, when, cost):
    response = client.post(
        "/api/appointments/",
        json={
            "pet_id": pet_id,
            "scheduled_at": when,
            "vet_name": "Dr. Garcia",
            "reason": "Checkup",
            "cost": cost,
        },
    )
    assert response.status_code == 201


def test_the_summary_of_an_owner(client):
    ana = add_owner(client, "Ana")
    max_id = add_pet(client, ana, "Max")
    luna_id = add_pet(client, ana, "Luna")
    add_appointment(client, max_id, "2026-03-10T10:00:00", "45.00")
    add_appointment(client, luna_id, "2026-05-02T09:30:00", "30.50")
    add_appointment(client, luna_id, "2025-11-20T16:00:00", "20.00")

    ben = add_owner(client, "Ben")
    rex_id = add_pet(client, ben, "Rex")
    add_appointment(client, rex_id, "2026-04-01T12:00:00", "99.99")

    response = client.get(f"/api/owners/{ana}/summary")
    assert response.status_code == 200
    assert response.json() == {
        "owner_id": ana,
        "year": None,
        "pet_count": 2,
        "total_spent": "95.50",
    }


def test_the_summary_of_one_year(client):
    ana = add_owner(client, "Ana")
    max_id = add_pet(client, ana, "Max")
    add_appointment(client, max_id, "2026-03-10T10:00:00", "45.00")
    add_appointment(client, max_id, "2025-11-20T16:00:00", "20.00")

    response = client.get(f"/api/owners/{ana}/summary?year=2026")
    assert response.status_code == 200
    assert response.json()["total_spent"] == "45.00"


def test_the_summary_of_an_owner_without_pets(client):
    ana = add_owner(client, "Ana")
    response = client.get(f"/api/owners/{ana}/summary")
    assert response.status_code == 200
    assert response.json()["pet_count"] == 0
    assert response.json()["total_spent"] == "0.00"


def test_the_summary_of_a_missing_owner_is_404(client):
    response = client.get("/api/owners/999/summary")
    assert response.status_code == 404


def test_a_year_that_is_not_a_number_is_422(client):
    ana = add_owner(client, "Ana")
    response = client.get(f"/api/owners/{ana}/summary?year=last")
    assert response.status_code == 422


# Health and medication costs


def health_cost(pet_id, year, cost_cents):
    return HealthRecord(
        pet_id=pet_id,
        record_type="vaccination",
        title="Rabies vaccine",
        record_date=date(year, 6, 1),
        cost_cents=cost_cents,
    )


def medication_cost(pet_id, year, cost_cents, bought=True):
    return Medication(
        pet_id=pet_id,
        name="Pills",
        dosage="5 mg",
        frequency_hours=24,
        start_at=datetime(year, 6, 1, 8),
        purchase_cost_cents=cost_cents,
        purchase_date=date(year, 6, 1) if bought else None,
    )


def test_adds_health_and_medication_costs():
    appointments = [visit(1, 2026, 4500)]
    health_records = [health_cost(1, 2026, 3500)]
    medications = [medication_cost(1, 2026, 1250)]
    result = count_pets_and_costs([1], appointments, None, health_records, medications)
    assert result == (1, 9250)


def test_health_and_medication_costs_of_other_years_and_owners_are_skipped():
    health_records = [health_cost(1, 2025, 1000), health_cost(9, 2026, 999)]
    medications = [medication_cost(1, 2025, 500), medication_cost(9, 2026, 700)]
    result = count_pets_and_costs([1], [], 2026, health_records, medications)
    assert result == (1, 0)


def test_a_medication_without_a_purchase_date_is_skipped():
    medications = [medication_cost(1, 2026, 800, bought=False)]
    assert count_pets_and_costs([1], [], None, [], medications) == (1, 0)


def test_the_summary_adds_all_three_costs(client):
    ana = add_owner(client, "Ana")
    max_id = add_pet(client, ana, "Max")
    add_appointment(client, max_id, "2026-03-10T10:00:00", "45.00")
    response = client.post(
        "/api/health/",
        json={
            "pet_id": max_id,
            "record_type": "vaccination",
            "title": "Rabies vaccine",
            "record_date": "2026-04-01",
            "cost": "35.00",
        },
    )
    assert response.status_code == 201
    response = client.post(
        "/api/medications/",
        json={
            "pet_id": max_id,
            "name": "Pills",
            "dosage": "5 mg",
            "frequency_hours": 24,
            "start_at": "2026-05-01T08:00:00",
            "purchase_cost": "12.50",
            "purchase_date": "2026-05-01",
        },
    )
    assert response.status_code == 201

    response = client.get(f"/api/owners/{ana}/summary")
    assert response.status_code == 200
    assert response.json()["total_spent"] == "92.50"
