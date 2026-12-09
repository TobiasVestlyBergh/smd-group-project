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
