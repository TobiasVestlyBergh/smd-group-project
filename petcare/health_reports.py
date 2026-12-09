"""Calculations for Vaccinations & Health Records.

Plain functions over lists of records, so they can be tested without the API
or the database (same idea as pet_reports.py and owner_reports.py).
"""

import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Only for type hints: health.py imports this module, so a normal import
    # here would be circular.
    from petcare.health import HealthRecord


def health_costs(records: list[HealthRecord], year: int, month: int) -> tuple[int, int]:
    """Return (monthly_cents, yearly_cents) for the given month and year.

    The date that counts is record_date. Records without a cost are skipped.
    """
    monthly_cents = 0
    yearly_cents = 0

    for record in records:
        if record.cost_cents is None:
            continue

        if record.record_date.year == year:
            yearly_cents += record.cost_cents

            if record.record_date.month == month:
                monthly_cents += record.cost_cents

    return monthly_cents, yearly_cents


def next_vaccination_due(
    records: list[HealthRecord], today: datetime.date
) -> datetime.date | None:
    """Return the closest next_due_date from today on, among vaccinations.

    Dates before today are not "next" and are ignored. None if there is none.
    """
    due_dates = [
        record.next_due_date
        for record in records
        if record.record_type == "vaccination"
        and record.next_due_date is not None
        and record.next_due_date >= today
    ]
    return min(due_dates, default=None)
