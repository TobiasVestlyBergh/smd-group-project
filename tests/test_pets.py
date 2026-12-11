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


def test_combined_pet_expenses(client):
    owner = client.post(
        "/api/owners/",
        json={
            "name": "John Smith",
            "email": "john@example.com",
        },
    )
    assert owner.status_code == 201

    pet = client.post(
        "/api/pets/",
        json={
            "name": "Max",
            "age": 4,
            "breed": "Labrador",
            "owner_id": owner.json()["id"],
        },
    )
    assert pet.status_code == 201
    pet_id = pet.json()["id"]

    appointment = client.post(
        "/api/appointments/",
        json={
            "pet_id": pet_id,
            "scheduled_at": "2026-12-01T10:00:00",
            "vet_name": "Test Vet",
            "reason": "Checkup",
            "cost": "120.00",
        },
    )
    assert appointment.status_code == 201

    health = client.post(
        "/api/health/",
        json={
            "pet_id": pet_id,
            "record_type": "vaccination",
            "title": "Vaccination",
            "record_date": "2026-12-02",
            "cost": "30.00",
        },
    )
    assert health.status_code == 201

    medication = client.post(
        "/api/medications/",
        json={
            "pet_id": pet_id,
            "name": "Test Medication",
            "dosage": "1 tablet",
            "frequency_hours": 24,
            "start_at": "2026-12-03T10:00:00",
            "purchase_cost": "25.00",
            "purchase_date": "2026-12-03",
        },
    )
    assert medication.status_code == 201

    response = client.get(f"/api/pets/{pet_id}/expenses?year=2026&month=12")
    assert response.status_code == 200
    result = response.json()

    assert result["monthly_vet"] == "120.00"
    assert result["monthly_health"] == "30.00"
    assert result["monthly_medications"] == "25.00"
    assert result["monthly_total"] == "175.00"
    assert result["yearly_total"] == "175.00"

    november = client.get(f"/api/pets/{pet_id}/expenses?year=2026&month=11")
    assert november.status_code == 200
    assert november.json()["monthly_total"] == "0.00"
    assert november.json()["yearly_total"] == "175.00"


def test_expenses_for_missing_pet(client):
    response = client.get("/api/pets/999/expenses?year=2026&month=12")
    assert response.status_code == 404


def test_expenses_invalid_month(client):
    owner = client.post(
        "/api/owners/",
        json={
            "name": "John Smith",
            "email": "john@example.com",
        },
    )
    assert owner.status_code == 201

    pet = client.post(
        "/api/pets/",
        json={
            "name": "Max",
            "age": 4,
            "breed": "Labrador",
            "owner_id": owner.json()["id"],
        },
    )
    assert pet.status_code == 201
    pet_id = pet.json()["id"]

    response = client.get(f"/api/pets/{pet_id}/expenses?year=2026&month=13")
    assert response.status_code == 400
