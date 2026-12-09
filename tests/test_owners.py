import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from petcare.db import Base, get_session
from petcare.main import app

ANA = {"name": "Ana Lopez", "email": "ana@example.com", "phone": "600111222"}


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


def create_ana(client):
    response = client.post("/api/owners/", json=ANA)
    assert response.status_code == 201
    return response.json()["id"]


# Create and list


def test_the_list_is_empty_at_the_start(client):
    response = client.get("/api/owners/")
    assert response.status_code == 200
    assert response.json() == []


def test_create_an_owner(client):
    response = client.post("/api/owners/", json=ANA)
    assert response.status_code == 201
    assert response.json() == {"id": 1, **ANA}


def test_the_phone_is_optional(client):
    response = client.post(
        "/api/owners/", json={"name": "Ben", "email": "ben@example.com"}
    )
    assert response.status_code == 201
    assert response.json()["phone"] is None


def test_an_empty_name_is_400(client):
    response = client.post("/api/owners/", json={**ANA, "name": "   "})
    assert response.status_code == 400


def test_an_email_without_at_is_400(client):
    response = client.post("/api/owners/", json={**ANA, "email": "ana.example.com"})
    assert response.status_code == 400


def test_a_missing_field_is_422(client):
    response = client.post("/api/owners/", json={"name": "Ana"})
    assert response.status_code == 422


# Read one


def test_get_an_owner(client):
    owner_id = create_ana(client)
    response = client.get(f"/api/owners/{owner_id}")
    assert response.status_code == 200
    assert response.json() == {"id": owner_id, **ANA}


def test_a_missing_owner_is_404(client):
    response = client.get("/api/owners/999")
    assert response.status_code == 404


def test_an_id_that_is_not_a_number_is_422(client):
    response = client.get("/api/owners/abc")
    assert response.status_code == 422


# Update


def test_update_an_owner(client):
    owner_id = create_ana(client)
    new_data = {"name": "Ana Lopez", "email": "ana.lopez@example.com", "phone": None}
    response = client.put(f"/api/owners/{owner_id}", json=new_data)
    assert response.status_code == 200
    assert response.json() == {"id": owner_id, **new_data}
    assert client.get(f"/api/owners/{owner_id}").json()["email"] == (
        "ana.lopez@example.com"
    )


def test_update_a_missing_owner_is_404(client):
    response = client.put("/api/owners/999", json=ANA)
    assert response.status_code == 404


def test_update_with_an_empty_name_is_400(client):
    owner_id = create_ana(client)
    response = client.put(f"/api/owners/{owner_id}", json={**ANA, "name": ""})
    assert response.status_code == 400
    assert client.get(f"/api/owners/{owner_id}").json()["name"] == "Ana Lopez"


# Delete


def test_delete_an_owner(client):
    owner_id = create_ana(client)
    response = client.delete(f"/api/owners/{owner_id}")
    assert response.status_code == 204
    assert client.get(f"/api/owners/{owner_id}").status_code == 404


def test_delete_a_missing_owner_is_404(client):
    response = client.delete("/api/owners/999")
    assert response.status_code == 404


def test_an_owner_with_pets_cannot_be_deleted(client):
    owner_id = create_ana(client)
    pet = {"name": "Max", "age": 4, "breed": "Labrador", "owner_id": owner_id}
    assert client.post("/api/pets/", json=pet).status_code == 201

    response = client.delete(f"/api/owners/{owner_id}")
    assert response.status_code == 400
    assert client.get(f"/api/owners/{owner_id}").status_code == 200
