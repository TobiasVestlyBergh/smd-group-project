"""Financial calculations for Owners."""

from petcare.appointments import Appointment


def count_pets_and_costs(
    pet_ids: list[int],
    appointments: list[Appointment],
    year: int | None = None,
    health_records: list | None = None,
    medications: list | None = None,
) -> tuple[int, int]:
    """Return the number of pets of an owner and what they cost, in cents.

    The cost adds up the vet appointments, the health records and the
    medications of the owner's pets. Items without a cost are skipped. If a
    year is given, only that year's items count.
    """
    if health_records is None:
        health_records = []
    if medications is None:
        medications = []
    pets = set(pet_ids)
    total_cents = 0

    # Vet appointments: the fee, on the day of the appointment.
    for appointment in appointments:
        if appointment.pet_id not in pets or appointment.cost_cents is None:
            continue
        if year is not None and appointment.scheduled_at.year != year:
            continue
        total_cents += appointment.cost_cents

    # Health records: costs paid apart from an appointment, on the record date.
    for record in health_records:
        if record.pet_id not in pets or record.cost_cents is None:
            continue
        if year is not None and record.record_date.year != year:
            continue
        total_cents += record.cost_cents

    # Medications: the purchase cost, on the purchase date.
    for medication in medications:
        if medication.pet_id not in pets or medication.purchase_cost_cents is None:
            continue
        if medication.purchase_date is None:
            continue
        if year is not None and medication.purchase_date.year != year:
            continue
        total_cents += medication.purchase_cost_cents

    return len(pets), total_cents
