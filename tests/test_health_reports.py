from datetime import date

from petcare.health import HealthRecord
from petcare.health_reports import health_costs, next_vaccination_due

TODAY = date(2026, 12, 9)


def record(
    record_date="2026-12-01",
    cost_cents=None,
    record_type="vaccination",
    next_due_date=None,
):
    """Build a health record in memory: no database needed."""
    return HealthRecord(
        pet_id=1,
        record_type=record_type,
        title="Rabies vaccine",
        record_date=date.fromisoformat(record_date),
        next_due_date=date.fromisoformat(next_due_date) if next_due_date else None,
        cost_cents=cost_cents,
    )


# --- health_costs -----------------------------------------------------------


def test_monthly_and_yearly_costs():
    records = [
        record("2026-12-01", cost_cents=3500),
        record("2026-12-20", cost_cents=1000),
        record("2026-03-15", cost_cents=7500),
    ]
    assert health_costs(records, 2026, 12) == (4500, 12000)


def test_other_year_does_not_count():
    records = [
        record("2026-12-01", cost_cents=3500),
        record("2025-12-01", cost_cents=9900),
    ]
    assert health_costs(records, 2026, 12) == (3500, 3500)


def test_records_without_cost_do_not_count():
    records = [
        record("2026-12-01", cost_cents=3500),
        record("2026-12-02", cost_cents=None),
    ]
    assert health_costs(records, 2026, 12) == (3500, 3500)


def test_no_records_cost_nothing():
    assert health_costs([], 2026, 12) == (0, 0)


# --- next_vaccination_due ---------------------------------------------------


def test_next_vaccination_is_the_closest_future_date():
    records = [
        record(next_due_date="2027-12-01"),
        record(next_due_date="2027-03-01"),
    ]
    assert next_vaccination_due(records, TODAY) == date(2027, 3, 1)


def test_next_vaccination_ignores_past_dates():
    records = [
        record(record_date="2025-01-01", next_due_date="2026-01-01"),
        record(next_due_date="2027-12-01"),
    ]
    assert next_vaccination_due(records, TODAY) == date(2027, 12, 1)


def test_next_vaccination_counts_today():
    records = [record(record_date="2026-01-01", next_due_date="2026-12-09")]
    assert next_vaccination_due(records, TODAY) == TODAY


def test_next_vaccination_ignores_other_record_types():
    records = [
        record(record_type="checkup", next_due_date="2027-01-01"),
        record(next_due_date="2027-12-01"),
    ]
    assert next_vaccination_due(records, TODAY) == date(2027, 12, 1)


def test_next_vaccination_is_none_without_one():
    assert next_vaccination_due([], TODAY) is None
    only_past = [record(record_date="2025-01-01", next_due_date="2026-01-01")]
    assert next_vaccination_due(only_past, TODAY) is None
    no_due_date = [record(next_due_date=None)]
    assert next_vaccination_due(no_due_date, TODAY) is None
