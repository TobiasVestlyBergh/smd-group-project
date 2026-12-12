from datetime import datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from petcare.appointments import (
    Appointment,
    costs_by_pet,
    from_cents,
    to_cents,
    upcoming,
)
from petcare.db import Base, get_session
from petcare.main import app

# Fixtures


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
    client = TestClient(app)
    # Appointments need real pets: these two get the ids 1 and 2.
    assert create_pet(client, "Luna") == 1
    assert create_pet(client, "Max") == 2
    yield client
    app.dependency_overrides.clear()


def create_pet(client, name):
    """Create an owner and a pet through the API; return the pet id."""
    owner = client.post(
        "/api/owners/",
        json={"name": "Sofia", "email": f"{name.lower()}@example.com"},
    )
    assert owner.status_code == 201
    pet = client.post(
        "/api/pets/",
        json={
            "name": name,
            "age": 3,
            "breed": "Labrador",
            "owner_id": owner.json()["id"],
        },
    )
    assert pet.status_code == 201
    return pet.json()["id"]


def appointment(**changes):
    data = {
        "pet_id": 1,
        "scheduled_at": "2026-12-10T10:30:00",
        "vet_name": "Dr. López",
        "reason": "Annual check-up",
        "cost": "45.00",
    }
    data.update(changes)
    return data


# Money: the pure functions


def test_euros_are_stored_as_cents():
    assert to_cents(Decimal("45.00")) == 4500
    assert to_cents(Decimal("19.99")) == 1999


def test_cents_are_shown_as_euros_with_two_decimals():
    assert str(from_cents(4500)) == "45.00"
    assert str(from_cents(5)) == "0.05"


def test_no_cost_stays_empty():
    assert to_cents(None) is None
    assert from_cents(None) is None


def test_a_free_visit_is_allowed():
    assert to_cents(Decimal("0.00")) == 0


def test_a_negative_cost_is_refused():
    with pytest.raises(ValueError, match="can't be negative"):
        to_cents(Decimal("-20.00"))


def test_a_fraction_of_a_cent_is_refused():
    with pytest.raises(ValueError, match="fraction of a cent"):
        to_cents(Decimal("45.005"))


# The API


def test_create_an_appointment(client):
    response = client.post("/api/appointments/", json=appointment())
    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "pet_id": 1,
        "scheduled_at": "2026-12-10T10:30:00",
        "vet_name": "Dr. López",
        "reason": "Annual check-up",
        "cost": "45.00",
    }


def test_the_cost_is_optional(client):
    new = appointment()
    del new["cost"]
    response = client.post("/api/appointments/", json=new)
    assert response.status_code == 201
    assert response.json()["cost"] is None


def test_the_list_is_empty_at_the_start(client):
    response = client.get("/api/appointments/")
    assert response.status_code == 200
    assert response.json() == []


def test_the_list_shows_the_earliest_appointment_first(client):
    client.post(
        "/api/appointments/", json=appointment(scheduled_at="2026-12-10T10:30:00")
    )
    client.post(
        "/api/appointments/", json=appointment(scheduled_at="2026-12-05T09:00:00")
    )
    dates = [a["scheduled_at"] for a in client.get("/api/appointments/").json()]
    assert dates == ["2026-12-05T09:00:00", "2026-12-10T10:30:00"]


def test_the_list_can_be_filtered_by_pet(client):
    client.post("/api/appointments/", json=appointment(pet_id=1))
    client.post("/api/appointments/", json=appointment(pet_id=2))
    listed = client.get("/api/appointments/?pet_id=2").json()
    assert len(listed) == 1
    assert listed[0]["pet_id"] == 2


def test_a_negative_cost_gets_400_and_is_not_saved(client):
    response = client.post("/api/appointments/", json=appointment(cost="-20.00"))
    assert response.status_code == 400
    assert response.json()["detail"] == "the cost can't be negative"
    assert client.get("/api/appointments/").json() == []


def test_a_fraction_of_a_cent_gets_400(client):
    response = client.post("/api/appointments/", json=appointment(cost="45.005"))
    assert response.status_code == 400
    assert response.json()["detail"] == "the cost can't have a fraction of a cent"


def test_a_date_in_the_wrong_format_gets_422(client):
    response = client.post(
        "/api/appointments/", json=appointment(scheduled_at="31/12/2026")
    )
    assert response.status_code == 422


# --- Costs by pet -----------------------------------------------------------


def test_costs_by_pet_adds_the_costs_of_each_pet():
    appointments = [
        Appointment(pet_id=1, cost_cents=4500),
        Appointment(pet_id=2, cost_cents=1999),
        Appointment(pet_id=1, cost_cents=3000),
        Appointment(pet_id=1, cost_cents=None),
    ]
    result = costs_by_pet(appointments)
    assert [(c.pet_id, c.appointments, str(c.total)) for c in result] == [
        (1, 3, "75.00"),
        (2, 1, "19.99"),
    ]


def test_costs_by_pet_of_no_appointments_is_empty():
    assert costs_by_pet([]) == []


def test_costs_endpoint(client):
    client.post("/api/appointments/", json=appointment(pet_id=1, cost="45.00"))
    client.post("/api/appointments/", json=appointment(pet_id=1, cost="30.00"))
    client.post("/api/appointments/", json=appointment(pet_id=2, cost="19.99"))
    response = client.get("/api/appointments/costs")
    assert response.status_code == 200
    assert response.json() == [
        {"pet_id": 1, "appointments": 2, "total": "75.00"},
        {"pet_id": 2, "appointments": 1, "total": "19.99"},
    ]


# --- Upcoming appointments --------------------------------------------------


def test_upcoming_keeps_only_appointments_from_now_on():
    now = datetime(2026, 12, 6, 12, 0)
    appointments = [
        Appointment(id=1, scheduled_at=datetime(2026, 12, 6, 11, 59)),
        Appointment(id=2, scheduled_at=datetime(2026, 12, 6, 12, 0)),
        Appointment(id=3, scheduled_at=datetime(2026, 12, 10, 9, 0)),
    ]
    result = upcoming(appointments, now)
    assert [appointment.id for appointment in result] == [2, 3]


def test_upcoming_of_only_past_appointments_is_empty():
    now = datetime(2026, 12, 6, 12, 0)
    appointments = [Appointment(id=1, scheduled_at=datetime(2026, 1, 1, 9, 0))]
    assert upcoming(appointments, now) == []


def test_upcoming_endpoint(client):
    client.post(
        "/api/appointments/", json=appointment(scheduled_at="2099-06-01T09:00:00")
    )
    client.post(
        "/api/appointments/", json=appointment(scheduled_at="2000-01-01T09:00:00")
    )
    client.post(
        "/api/appointments/",
        json=appointment(pet_id=2, scheduled_at="2099-01-01T09:00:00"),
    )

    response = client.get("/api/appointments/upcoming")
    assert response.status_code == 200
    dates = [a["scheduled_at"] for a in response.json()]
    assert dates == ["2099-01-01T09:00:00", "2099-06-01T09:00:00"]

    only_pet_2 = client.get("/api/appointments/upcoming?pet_id=2").json()
    assert [a["pet_id"] for a in only_pet_2] == [2]


# --- Read one, update, delete -----------------------------------------------


def test_get_one_appointment(client):
    client.post("/api/appointments/", json=appointment())
    response = client.get("/api/appointments/1")
    assert response.status_code == 200
    assert response.json()["vet_name"] == "Dr. López"


def test_get_a_missing_appointment_gets_404(client):
    response = client.get("/api/appointments/99")
    assert response.status_code == 404
    assert response.json()["detail"] == "Appointment not found"


def test_update_an_appointment(client):
    client.post("/api/appointments/", json=appointment())
    response = client.put(
        "/api/appointments/1", json=appointment(reason="Vaccine", cost="30.00")
    )
    assert response.status_code == 200
    assert response.json()["reason"] == "Vaccine"
    assert response.json()["cost"] == "30.00"
    assert client.get("/api/appointments/1").json()["reason"] == "Vaccine"


def test_update_with_a_negative_cost_gets_400_and_changes_nothing(client):
    client.post("/api/appointments/", json=appointment())
    response = client.put("/api/appointments/1", json=appointment(cost="-5.00"))
    assert response.status_code == 400
    assert client.get("/api/appointments/1").json()["cost"] == "45.00"


def test_update_a_missing_appointment_gets_404(client):
    response = client.put("/api/appointments/99", json=appointment())
    assert response.status_code == 404


def test_delete_an_appointment(client):
    client.post("/api/appointments/", json=appointment())
    response = client.delete("/api/appointments/1")
    assert response.status_code == 204
    assert client.get("/api/appointments/1").status_code == 404


def test_delete_a_missing_appointment_gets_404(client):
    response = client.delete("/api/appointments/99")
    assert response.status_code == 404


# The pet must exist


def test_an_unknown_pet_gets_404_and_is_not_saved(client):
    response = client.post("/api/appointments/", json=appointment(pet_id=99))
    assert response.status_code == 404
    assert response.json()["detail"] == "Pet not found"
    assert client.get("/api/appointments/").json() == []


def test_a_broken_cost_is_checked_before_the_pet(client):
    response = client.post("/api/appointments/", json=appointment(pet_id=99, cost="-5"))
    assert response.status_code == 400


def test_update_to_an_unknown_pet_gets_404_and_changes_nothing(client):
    created = client.post("/api/appointments/", json=appointment()).json()
    response = client.put(
        f"/api/appointments/{created['id']}", json=appointment(pet_id=99)
    )
    assert response.status_code == 404
    after = client.get(f"/api/appointments/{created['id']}").json()
    assert after["pet_id"] == 1
