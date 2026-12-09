import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from petcare.db import Base, get_session
from petcare.main import app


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
        "record_type": "vaccination",
        "title": "Rabies vaccine",
        "record_date": "2026-12-01",
    }
    data.update(overrides)
    return data


def test_create_and_list(client):
    create_pet(client)
    response = client.post("/api/health/", json=payload())
    assert response.status_code == 201
    assert response.json()["title"] == "Rabies vaccine"
    assert response.json()["id"] == 1

    response = client.get("/api/health/")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_list_filters_by_pet(client):
    luna = create_pet(client, "Luna")
    milo = create_pet(client, "Milo")
    client.post("/api/health/", json=payload(pet_id=luna))
    client.post("/api/health/", json=payload(pet_id=milo))
    listed = client.get(f"/api/health/?pet_id={milo}").json()
    assert len(listed) == 1
    assert listed[0]["pet_id"] == milo


def test_list_filters_by_record_type(client):
    create_pet(client)
    client.post("/api/health/", json=payload(record_type="vaccination"))
    client.post("/api/health/", json=payload(record_type="checkup"))
    listed = client.get("/api/health/?record_type=checkup").json()
    assert len(listed) == 1
    assert listed[0]["record_type"] == "checkup"


def test_list_is_ordered_by_date(client):
    create_pet(client)
    client.post("/api/health/", json=payload(record_date="2026-12-01"))
    client.post("/api/health/", json=payload(record_date="2026-06-01"))
    dates = [r["record_date"] for r in client.get("/api/health/").json()]
    assert dates == ["2026-06-01", "2026-12-01"]


def test_wrong_shape_returns_422(client):
    # Pydantic rejects missing fields and wrong types by itself.
    data = payload()
    del data["title"]
    assert client.post("/api/health/", json=data).status_code == 422
    bad_date = payload(record_date="31/03/2026")
    assert client.post("/api/health/", json=bad_date).status_code == 422


def test_broken_business_rules_return_400(client):
    create_pet(client)
    assert client.post("/api/health/", json=payload(title="")).status_code == 400
    bad_type = payload(record_type="haircut")
    assert client.post("/api/health/", json=bad_type).status_code == 400


def test_next_due_date_must_be_after_record_date(client):
    create_pet(client)
    bad_dates = payload(record_date="2026-12-01", next_due_date="2026-11-01")
    assert client.post("/api/health/", json=bad_dates).status_code == 400

    same_day = payload(record_date="2026-12-01", next_due_date="2026-12-01")
    assert client.post("/api/health/", json=same_day).status_code == 400

    good_dates = payload(record_date="2026-12-01", next_due_date="2027-12-01")
    assert client.post("/api/health/", json=good_dates).status_code == 201


def test_unknown_pet_returns_404(client):
    response = client.post("/api/health/", json=payload(pet_id=999))
    assert response.status_code == 404
    assert response.json()["detail"] == "Pet not found"


def test_business_rules_are_checked_before_the_pet(client):
    # No pet exists, but the broken rule is reported first (400, not 404).
    response = client.post("/api/health/", json=payload(pet_id=999, title=""))
    assert response.status_code == 400


def create_record(client, **overrides):
    """Create a pet and a health record for it; return the record id."""
    pet_id = create_pet(client)
    response = client.post("/api/health/", json=payload(pet_id=pet_id, **overrides))
    assert response.status_code == 201
    return response.json()["id"]


def test_get_one(client):
    record_id = create_record(client)
    response = client.get(f"/api/health/{record_id}")
    assert response.status_code == 200
    assert response.json()["id"] == record_id
    assert response.json()["title"] == "Rabies vaccine"


def test_get_missing_record_returns_404(client):
    response = client.get("/api/health/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Health record not found"


def test_update(client):
    record_id = create_record(client)
    changed = payload(title="Rabies booster", next_due_date="2027-12-01")
    response = client.put(f"/api/health/{record_id}", json=changed)
    assert response.status_code == 200
    assert response.json()["title"] == "Rabies booster"
    assert response.json()["next_due_date"] == "2027-12-01"

    # The change is saved, not only returned.
    stored = client.get(f"/api/health/{record_id}").json()
    assert stored["title"] == "Rabies booster"


def test_update_missing_record_returns_404(client):
    create_pet(client)
    response = client.put("/api/health/999", json=payload())
    assert response.status_code == 404
    assert response.json()["detail"] == "Health record not found"


def test_update_breaking_a_rule_returns_400(client):
    record_id = create_record(client)
    response = client.put(f"/api/health/{record_id}", json=payload(title=""))
    assert response.status_code == 400

    # The record is left unchanged.
    stored = client.get(f"/api/health/{record_id}").json()
    assert stored["title"] == "Rabies vaccine"


def test_delete(client):
    record_id = create_record(client)
    assert client.delete(f"/api/health/{record_id}").status_code == 204
    assert client.get(f"/api/health/{record_id}").status_code == 404


def test_cost_is_optional(client):
    record_id = create_record(client)
    assert client.get(f"/api/health/{record_id}").json()["cost"] is None


def test_cost_is_returned_as_decimal_text(client):
    record_id = create_record(client, cost="35")
    assert client.get(f"/api/health/{record_id}").json()["cost"] == "35.00"

    changed = payload(cost="12.5")
    response = client.put(f"/api/health/{record_id}", json=changed)
    assert response.json()["cost"] == "12.50"


def test_invalid_cost_returns_400(client):
    pet_id = create_pet(client)
    for bad in ["-1.00", "12.345", "abc", "", "NaN", "100000.01", "1" + "0" * 20]:
        response = client.post("/api/health/", json=payload(pet_id=pet_id, cost=bad))
        assert response.status_code == 400, bad


def test_cost_must_be_text(client):
    # Numbers are rejected by Pydantic, so a float never reaches the API.
    pet_id = create_pet(client)
    response = client.post("/api/health/", json=payload(pet_id=pet_id, cost=35.5))
    assert response.status_code == 422


# --- Summary ----------------------------------------------------------------


def test_summary_with_known_numbers(client):
    luna = create_pet(client, "Luna")
    milo = create_pet(client, "Milo")
    next_year = datetime.date.today().year + 1
    records = [
        # Luna, December 2026: 35.00 + 10.00 in the month.
        payload(pet_id=luna, record_date="2026-12-01", cost="35.00"),
        payload(pet_id=luna, record_date="2026-12-20", cost="10.00"),
        # Luna, March 2026: only in the year.
        payload(pet_id=luna, record_date="2026-03-15", cost="75.00"),
        # Luna, other year and no cost: not counted.
        payload(pet_id=luna, record_date="2025-12-01", cost="99.00"),
        payload(pet_id=luna, record_date="2026-12-05"),
        # Luna, the vaccine due next.
        payload(
            pet_id=luna,
            record_date="2026-06-01",
            next_due_date=f"{next_year}-06-01",
        ),
        # Milo: not Luna's money.
        payload(pet_id=milo, record_date="2026-12-01", cost="500.00"),
    ]
    for data in records:
        assert client.post("/api/health/", json=data).status_code == 201

    response = client.get(f"/api/health/summary?pet_id={luna}&year=2026&month=12")
    assert response.status_code == 200
    assert response.json() == {
        "pet_id": luna,
        "year": 2026,
        "month": 12,
        "monthly_cost": "45.00",
        "yearly_cost": "120.00",
        "next_vaccination_due": f"{next_year}-06-01",
    }


def test_summary_without_records(client):
    pet_id = create_pet(client)
    response = client.get(f"/api/health/summary?pet_id={pet_id}&year=2026&month=12")
    assert response.status_code == 200
    assert response.json()["monthly_cost"] == "0.00"
    assert response.json()["yearly_cost"] == "0.00"
    assert response.json()["next_vaccination_due"] is None


def test_summary_unknown_pet_returns_404(client):
    response = client.get("/api/health/summary?pet_id=999&year=2026&month=12")
    assert response.status_code == 404
    assert response.json()["detail"] == "Pet not found"


def test_summary_month_out_of_range_returns_400(client):
    pet_id = create_pet(client)
    for month in [0, 13]:
        url = f"/api/health/summary?pet_id={pet_id}&year=2026&month={month}"
        assert client.get(url).status_code == 400, month


def test_summary_missing_parameter_returns_422(client):
    pet_id = create_pet(client)
    assert (
        client.get(f"/api/health/summary?pet_id={pet_id}&year=2026").status_code == 422
    )
    assert client.get("/api/health/summary?year=2026&month=12").status_code == 422
    assert client.get("/api/health/summary").status_code == 422
