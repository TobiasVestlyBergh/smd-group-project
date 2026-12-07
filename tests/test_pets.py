import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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
    yield TestClient(app)
    app.dependency_overrides.clear()


# The API


def test_the_list_is_empty_at_the_start(client):
    response = client.get("/api/pets/")
    assert response.status_code == 200
    assert response.json() == []


def test_create_a_pet(client):
    owner_response = client.post(
        "/api/owners/",
        json={
            "name": "John Smith",
            "email": "john@example.com",
        },
    )
    assert owner_response.status_code == 201
    owner_id = owner_response.json()["id"]

    response = client.post(
        "/api/pets/",
        json={
            "name": "Max",
            "age": 4,
            "breed": "Labrador",
            "owner_id": owner_id,
        },
    )

    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "Max",
        "age": 4,
        "breed": "Labrador",
        "owner_id": owner_id,
    }


def test_get_a_pet(client):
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

    response = client.get(f"/api/pets/{pet_id}")

    assert response.status_code == 200
    assert response.json() == pet_response.json()

def test_update_a_pet(client):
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

    response = client.put(
        f"/api/pets/{pet_id}",
        json={
            "name": "Max",
            "age": 5,
            "breed": "Labrador",
            "owner_id": owner_id,
        },
    )

    assert response.status_code == 200
    assert response.json()["age"] == 5
    assert response.json()["id"] == pet_id

    saved = client.get(f"/api/pets/{pet_id}")
    assert saved.status_code == 200
    assert saved.json() == response.json()


def test_delete_a_pet(client):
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

    response = client.delete(f"/api/pets/{pet_id}")

    assert response.status_code == 204

    deleted = client.get(f"/api/pets/{pet_id}")
    assert deleted.status_code == 404
    assert deleted.json()["detail"] == "Pet not found"


def test_negative_age_gets_400(client):
    owner_response = client.post(
        "/api/owners/",
        json={
            "name": "John Smith",
            "email": "john@example.com",
        },
    )
    assert owner_response.status_code == 201
    owner_id = owner_response.json()["id"]

    response = client.post(
        "/api/pets/",
        json={
            "name": "Max",
            "age": -5,
            "breed": "Labrador",
            "owner_id": owner_id,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Age cannot be negative"
    assert client.get("/api/pets/").json() == []



def test_empty_name_gets_400(client):
    owner_response = client.post(
        "/api/owners/",
        json={
            "name": "John Smith",
            "email": "john@example.com",
        },
    )
    assert owner_response.status_code == 201
    owner_id = owner_response.json()["id"]

    response = client.post(
        "/api/pets/",
        json={
            "name": "",
            "age": 4,
            "breed": "Labrador",
            "owner_id": owner_id,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Name cannot be empty"
    assert client.get("/api/pets/").json() == []


def test_nonexistent_owner_gets_404(client):
    response = client.post(
        "/api/pets/",
        json={
            "name": "Max",
            "age": 4,
            "breed": "Labrador",
            "owner_id": 999,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Owner not found"
    assert client.get("/api/pets/").json() == []



def test_get_nonexistent_pet_gets_404(client):
    response = client.get("/api/pets/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Pet not found"


def test_delete_nonexistent_pet_gets_404(client):
    response = client.delete("/api/pets/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Pet not found"



def test_invalid_age_type_gets_422(client):
    response = client.post(
        "/api/pets/",
        json={
            "name": "Max",
            "age": "five",
            "breed": "Labrador",
            "owner_id": 1,
        },
    )

    assert response.status_code == 422
    assert client.get("/api/pets/").json() == []


def test_invalid_pet_id_gets_422(client):
    response = client.delete("/api/pets/abc")

    assert response.status_code == 422



def test_update_nonexistent_pet_gets_404(client):
    response = client.put(
        "/api/pets/999",
        json={
            "name": "Max",
            "age": 5,
            "breed": "Labrador",
            "owner_id": 1,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Pet not found"



def test_update_negative_age_gets_400(client):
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

    response = client.put(
        f"/api/pets/{pet_id}",
        json={
            "name": "Max",
            "age": -5,
            "breed": "Labrador",
            "owner_id": owner_id,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Age cannot be negative"

    saved = client.get(f"/api/pets/{pet_id}")
    assert saved.status_code == 200
    assert saved.json()["age"] == 4


def test_delete_pet_with_medication_gets_400(client):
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

    medication_response = client.post(
        "/api/medications/",
        json={
            "pet_id": pet_id,
            "name": "Test Medication",
            "dosage": "1 tablet",
            "frequency_hours": 24,
            "start_at": "2026-12-07T14:00:00",
            "end_at": "2026-12-14T14:00:00",
            "notes": "Testing deletion protection",
        },
    )
    assert medication_response.status_code == 201

    response = client.delete(f"/api/pets/{pet_id}")

    assert response.status_code == 400
    assert response.json()["detail"] == "Pet has existing records"
    assert client.get(f"/api/pets/{pet_id}").status_code == 200