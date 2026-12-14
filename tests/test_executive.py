from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bead_core.executive import (
    budget_reconciliation,
    critical_path,
    forecast_completion,
    has_cycle,
    kpi_value,
    schedule_variance,
)


def test_schedule_variance_is_forecast_minus_baseline():
    assert schedule_variance(date(2026, 6, 30), date(2026, 7, 15)) == 15
    assert schedule_variance(date(2026, 6, 30), date(2026, 6, 20)) == -10


def test_forecast_completion_returns_none_before_start_progress():
    assert forecast_completion(0, date(2026, 1, 1), date(2026, 1, 15)) is None


def test_forecast_completion_preserves_missing_or_completed_behavior():
    assert forecast_completion(50, date(2026, 1, 1), date(2026, 2, 1)) == date(2026, 3, 4)
    assert forecast_completion(100, date(2026, 1, 1), date(2026, 2, 1)) == date(2026, 2, 1)


def test_budget_reconciliation_returns_variance_and_remaining_commitment():
    result = budget_reconciliation(
        Decimal("100"),
        Decimal("30"),
        Decimal("20"),
        Decimal("95"),
    )
    assert result["remaining_commitment"] == Decimal("50")
    assert result["budget_variance"] == Decimal("5")


def test_budget_reconciliation_never_makes_negative_remaining_commitment():
    result = budget_reconciliation(
        Decimal("100"),
        Decimal("80"),
        Decimal("30"),
        Decimal("120"),
    )
    assert result["remaining_commitment"] == Decimal("0")
    assert result["budget_variance"] == Decimal("-20")


def test_kpi_missing_numerator_or_denominator_is_not_zero():
    assert kpi_value(numerator=None, denominator=Decimal("10")) is None
    assert kpi_value(numerator=Decimal("1"), denominator=None) is None
    assert kpi_value(numerator=Decimal("1"), denominator=Decimal("0")) is None
    assert kpi_value(numerator=Decimal("4"), denominator=Decimal("10")) == Decimal("0.4")


def test_dependency_cycle_detection_rejects_closed_loop():
    a, b, c = uuid4(), uuid4(), uuid4()
    assert has_cycle([a, b, c], [(a, b), (b, c), (c, a)]) is True


def test_dependency_cycle_detection_accepts_acyclic_graph():
    a, b, c = uuid4(), uuid4(), uuid4()
    assert has_cycle([a, b, c], [(a, b), (b, c)]) is False


def test_critical_path_returns_longest_duration_and_path():
    a, b, c = uuid4(), uuid4(), uuid4()
    result = critical_path(
        [
            {"id": a, "duration_days": 3},
            {"id": b, "duration_days": 5},
            {"id": c, "duration_days": 2},
        ],
        [(a, b, 0), (b, c, 1)],
    )
    assert result["duration_days"] == 11
    assert result["critical_path"] == [str(a), str(b), str(c)]


def test_critical_path_rejects_cycle():
    a, b = uuid4(), uuid4()
    with pytest.raises(ValueError, match="Circular dependencies"):
        critical_path(
            [{"id": a, "duration_days": 1}, {"id": b, "duration_days": 1}],
            [(a, b, 0), (b, a, 0)],
        )
