from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from petcare.db import Base, get_session
from petcare.main import app
from petcare.medications import Medication, next_dose_after


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine)

    def override_get_session():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def utc(*args):
    """Naive UTC datetime, like the values the app stores."""
    return datetime(*args, tzinfo=UTC).replace(tzinfo=None)


def create_pet(client, name="Luna"):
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


def post(client, **overrides):
    return client.post("/api/medications/", json=payload(**overrides))


def test_create_and_list(client):
    pet_id = create_pet(client)
    response = post(client, pet_id=pet_id)
    assert response.status_code == 201
    assert response.json()["name"] == "Amoxicillin"
    assert len(client.get("/api/medications/").json()) == 1


def test_list_filters_by_pet(client):
    luna = create_pet(client, "Luna")
    milo = create_pet(client, "Milo")
    post(client, pet_id=luna)
    post(client, pet_id=milo)
    assert len(client.get(f"/api/medications/?pet_id={milo}").json()) == 1


def test_unknown_pet_returns_404(client):
    assert post(client, pet_id=999).status_code == 404


def test_business_rules_return_400(client):
    pet_id = create_pet(client)
    assert post(client, pet_id=pet_id, frequency_hours=0).status_code == 400
    assert post(client, pet_id=pet_id, end_at="2025-12-31T08:00:00").status_code == 400
    assert post(client, pet_id=pet_id, name="  ").status_code == 400


def test_wrong_shape_returns_422(client):
    assert post(client, frequency_hours="often").status_code == 422
    assert post(client, purchase_date="not-a-date").status_code == 422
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


def test_get_update_delete(client):
    pet_id = create_pet(client)
    med_id = post(client, pet_id=pet_id).json()["id"]

    assert client.get(f"/api/medications/{med_id}").json()["name"] == "Amoxicillin"

    updated = client.put(
        f"/api/medications/{med_id}", json=payload(pet_id=pet_id, name="Meloxicam")
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Meloxicam"

    invalid = client.put(
        f"/api/medications/{med_id}", json=payload(pet_id=pet_id, frequency_hours=0)
    )
    assert invalid.status_code == 400

    assert client.delete(f"/api/medications/{med_id}").status_code == 204
    assert client.get(f"/api/medications/{med_id}").status_code == 404


def test_missing_medication_returns_404(client):
    assert client.get("/api/medications/999").status_code == 404
    assert client.put("/api/medications/999", json=payload()).status_code == 404
    assert client.delete("/api/medications/999").status_code == 404


def test_purchase_cost_is_returned_as_decimal_string(client):
    pet_id = create_pet(client)
    created = post(
        client, pet_id=pet_id, purchase_cost="12.5", purchase_date="2026-12-05"
    )
    assert created.status_code == 201
    assert created.json()["purchase_cost"] == "12.50"
    assert created.json()["purchase_date"] == "2026-12-05"
    assert post(client, pet_id=pet_id).json()["purchase_cost"] is None


def test_cost_rules(client):
    pet_id = create_pet(client)

    def with_cost(cost):
        return post(
            client, pet_id=pet_id, purchase_cost=cost, purchase_date="2026-12-05"
        )

    assert with_cost("-1.00").status_code == 400
    assert with_cost("10.505").status_code == 400
    assert with_cost("abc").status_code == 400
    assert with_cost("NaN").status_code == 400
    assert with_cost(12.5).status_code == 422  # a number, not a decimal string
    assert post(client, pet_id=pet_id, purchase_cost="5.00").status_code == 400


def test_cost_report_month_and_year(client):
    luna = create_pet(client, "Luna")
    milo = create_pet(client, "Milo")
    post(client, pet_id=luna, purchase_cost="12.50", purchase_date="2026-12-05")
    post(client, pet_id=luna, purchase_cost="7.25", purchase_date="2026-12-20")
    post(client, pet_id=luna, purchase_cost="10.00", purchase_date="2026-11-30")
    post(client, pet_id=luna)  # no cost: not counted
    post(client, pet_id=milo, purchase_cost="99.99", purchase_date="2026-12-05")

    base = f"/api/medications/costs?pet_id={luna}&year=2026"

    december = client.get(f"{base}&month=12").json()
    assert december["total"] == "19.75"
    assert december["count"] == 2
    assert december["currency"] == "EUR"

    whole_year = client.get(base).json()
    assert whole_year["total"] == "29.75"
    assert whole_year["count"] == 3
    assert whole_year["month"] is None

    january = client.get(f"{base}&month=1").json()
    assert january["total"] == "0.00"
    assert january["count"] == 0


def test_cost_report_validation(client):
    pet_id = create_pet(client)
    base = f"/api/medications/costs?pet_id={pet_id}&year=2026"
    assert client.get(f"{base}&month=13").status_code == 400
    assert (
        client.get(f"/api/medications/costs?pet_id={pet_id}&year=1800").status_code
        == 400
    )
    assert client.get("/api/medications/costs?pet_id=999&year=2026").status_code == 404
    assert client.get("/api/medications/costs?year=2026").status_code == 422
