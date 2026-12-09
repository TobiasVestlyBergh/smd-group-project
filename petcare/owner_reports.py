"""Financial calculations for Owners."""

from petcare.appointments import Appointment


def count_pets_and_costs(
    pet_ids: list[int], appointments: list[Appointment], year: int | None = None
) -> tuple[int, int]:
    """Return the number of pets of an owner and what they cost, in cents.

    Only the appointments of the owner's pets count. Appointments without a
    cost are skipped. If a year is given, only that year's appointments count.
    """
    pets = set(pet_ids)
    total_cents = 0

    for appointment in appointments:
        if appointment.pet_id not in pets or appointment.cost_cents is None:
            continue
        if year is not None and appointment.scheduled_at.year != year:
            continue
        total_cents += appointment.cost_cents

    return len(pets), total_cents
