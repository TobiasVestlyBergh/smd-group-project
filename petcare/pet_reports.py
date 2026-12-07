"""Financial calculations for Pet Profiles."""

from petcare.appointments import Appointment


def calculate_vet_costs(
    appointments: list[Appointment], year: int, month: int
) -> tuple[int, int]:
    monthly_cents = 0
    yearly_cents = 0

    for appointment in appointments:
        if appointment.cost_cents is None:
            continue

        if appointment.scheduled_at.year == year:
            yearly_cents += appointment.cost_cents

            if appointment.scheduled_at.month == month:
                monthly_cents += appointment.cost_cents

    return monthly_cents, yearly_cents
