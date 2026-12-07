from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from petcare.appointments import Appointment
from petcare.db import Base, get_session
from petcare.main import app
from petcare.pet_reports import calculate_vet_costs


@pytest.fixture
def client():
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


def test_monthly_and_yearly_vet_costs():
    appointments = [
        Appointment(
            scheduled_at=datetime(2026, 12, 10, tzinfo=UTC),
            cost_cents=4500,
        ),
        Appointment(
            scheduled_at=datetime(2026, 12, 20, tzinfo=UTC),
            cost_cents=7500,
        ),
        Appointment(
            scheduled_at=datetime(2026, 11, 15, tzinfo=UTC),
            cost_cents=5000,
        ),
        Appointment(
            scheduled_at=datetime(2025, 12, 10, tzinfo=UTC),
            cost_cents=3000,
        ),
        Appointment(
            scheduled_at=datetime(2026, 12, 15, tzinfo=UTC),
            cost_cents=None,
        ),
    ]

    assert calculate_vet_costs(appointments, 2026, 12) == (12000, 17000)


def test_no_appointments_returns_zero():
    assert calculate_vet_costs([], 2026, 12) == (0, 0)


def test_pet_vet_costs_endpoint(client):
    owner_response = client.post(
        "/api/owners/",
        json={
            "name": "John Smith",
            "email": "john@example.com",
        },
    )
    assert owner_response.status_code == 201
    owner_id = owner_response.json()["id"]

    pet_response = client.post(
        "/api/pets/",
        json={
            "name": "Max",
            "age": 4,
            "breed": "Labrador",
            "owner_id": owner_id,
        },
    )
    assert pet_response.status_code == 201
    pet_id = pet_response.json()["id"]

    for date, cost in [
        ("2026-12-10T10:30:00", "45.00"),
        ("2026-12-20T11:00:00", "75.00"),
        ("2026-11-15T10:00:00", "50.00"),
    ]:
        appointment_response = client.post(
            "/api/appointments/",
            json={
                "pet_id": pet_id,
                "scheduled_at": date,
                "vet_name": "Dr. Lopez",
                "reason": "Check-up",
                "cost": cost,
            },
        )
        assert appointment_response.status_code == 201

    response = client.get(f"/api/pets/{pet_id}/vet-costs?year=2026&month=12")

    assert response.status_code == 200
    assert response.json() == {
        "pet_id": pet_id,
        "year": 2026,
        "month": 12,
        "monthly_cost": "120.00",
        "yearly_cost": "170.00",
    }
