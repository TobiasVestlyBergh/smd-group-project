"""Sample data for the demo and for integration tests (database shared job).

Run it with:  uv run python -m petcare.seed

It only adds data if the database has no owners yet, so running it twice does
not duplicate anything. It uses each module's own model classes and does not
change any of them.

The data covers November and December 2026: appointments with fees, health
records and medications with purchase costs. One health record has its own
cost (a vaccine bought at a pharmacy) and one does not (it was included in
the appointment fee), to show the no-double-counting rule.
"""

from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from petcare.appointments import Appointment
from petcare.db import Base, SessionLocal, engine
from petcare.health import HealthRecord
from petcare.medications import Medication
from petcare.owners import Owner
from petcare.pets import Pet


def seed(session: Session) -> bool:
    """Add the sample data. Return False, and add nothing, if there are owners."""
    if session.scalars(select(Owner)).first() is not None:
        return False

    # --- Owners ---------------------------------------------------------------
    sofia = Owner(name="Sofia Garcia", email="sofia@example.com", phone="600111222")
    marco = Owner(name="Marco Rossi", email="marco@example.com")
    session.add_all([sofia, marco])
    session.flush()  # gives the owners their ids

    # --- Pets -----------------------------------------------------------------
    luna = Pet(name="Luna", age=3, breed="Labrador", owner_id=sofia.id)
    milo = Pet(name="Milo", age=5, breed="Siamese", owner_id=sofia.id)
    coco = Pet(name="Coco", age=2, breed="Beagle", owner_id=marco.id)
    session.add_all([luna, milo, coco])
    session.flush()  # gives the pets their ids

    # --- Vet appointments (fees in cents) -------------------------------------
    session.add_all(
        [
            Appointment(
                pet_id=luna.id,
                scheduled_at=datetime(2026, 11, 5, 10, 0),
                vet_name="Dr. Lopez",
                reason="Annual checkup and rabies vaccine",
                cost_cents=4500,
            ),
            Appointment(
                pet_id=milo.id,
                scheduled_at=datetime(2026, 11, 20, 16, 30),
                vet_name="Dr. Lopez",
                reason="Dental cleaning",
                cost_cents=8000,
            ),
            Appointment(
                pet_id=coco.id,
                scheduled_at=datetime(2026, 12, 3, 9, 15),
                vet_name="Dr. Martin",
                reason="Ear infection",
                cost_cents=6000,
            ),
            Appointment(
                pet_id=luna.id,
                scheduled_at=datetime(2026, 12, 18, 11, 0),
                vet_name="Dr. Lopez",
                reason="Follow-up visit",
                cost_cents=3000,
            ),
        ]
    )

    # --- Health records -------------------------------------------------------
    session.add_all(
        [
            # Included in the 5 November appointment fee: no cost here.
            HealthRecord(
                pet_id=luna.id,
                record_type="vaccination",
                title="Rabies vaccine",
                record_date=date(2026, 11, 5),
                next_due_date=date(2027, 11, 5),
                vet_name="Dr. Lopez",
                notes="Included in the appointment fee",
            ),
            # Bought at a pharmacy, paid apart from any appointment.
            HealthRecord(
                pet_id=luna.id,
                record_type="vaccination",
                title="Leptospirosis vaccine",
                record_date=date(2026, 12, 2),
                next_due_date=date(2027, 6, 2),
                notes="Bought at the pharmacy",
                cost_cents=3500,
            ),
            # Lab test billed apart from the appointment.
            HealthRecord(
                pet_id=milo.id,
                record_type="checkup",
                title="Blood test",
                record_date=date(2026, 11, 28),
                notes="Billed by the lab",
                cost_cents=5000,
            ),
            HealthRecord(
                pet_id=coco.id,
                record_type="illness",
                title="Ear infection",
                record_date=date(2026, 12, 3),
                vet_name="Dr. Martin",
            ),
        ]
    )

    # --- Medications (purchase costs in cents) --------------------------------
    session.add_all(
        [
            Medication(
                pet_id=coco.id,
                name="Ear drops",
                dosage="3 drops",
                frequency_hours=12,
                start_at=datetime(2026, 12, 3, 20, 0),
                end_at=datetime(2026, 12, 10, 20, 0),
                purchase_cost_cents=1850,
                purchase_date=date(2026, 12, 3),
            ),
            Medication(
                pet_id=milo.id,
                name="Deworming tablet",
                dosage="1 tablet",
                frequency_hours=24,
                start_at=datetime(2026, 11, 20, 9, 0),
                end_at=datetime(2026, 11, 22, 9, 0),
                purchase_cost_cents=1290,
                purchase_date=date(2026, 11, 20),
            ),
        ]
    )

    session.commit()
    return True


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)  # in case the API has not run yet
    with SessionLocal() as session:
        if seed(session):
            print("Sample data added.")
        else:
            print("The database already has owners: nothing added.")
