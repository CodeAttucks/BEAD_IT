from decimal import Decimal
import pytest
from pydantic import ValidationError
from bead_core.pilot import Scenario, forecast, recommendation, GUIDANCE


def scenario(**changes):
    values = dict(premises=10000, take_rate="0.45", monthly_arpu="65", annual_opex="1800000",
                  capex="15000000", discount_rate="0", years=10)
    values.update(changes)
    return Scenario(**values)


def test_financial_reference():
    result = forecast(scenario())
    assert Decimal(result["annual_revenue"]) == Decimal("3510000")
    assert Decimal(result["npv"]) == Decimal("2100000")
    assert result["simple_payback_years"] == "8.77"


def test_no_payback():
    assert forecast(scenario(take_rate=0))["simple_payback_years"] is None


def test_invalid_rate():
    with pytest.raises(ValidationError):
        scenario(take_rate="1.01")


@pytest.mark.parametrize("agent", list(GUIDANCE))
def test_advisory_agents(agent):
    assert "collect evidence first" in recommendation(agent, 0)
    assert "unverified" in recommendation(agent, 2)


def test_disconnected_critical_path():
    from uuid import uuid4
    from bead_core.executive import critical_path
    a, b = uuid4(), uuid4()
    assert critical_path([{"id": a, "duration_days": 1}, {"id": b, "duration_days": 10}], []) == {"duration_days": 10, "critical_path": [str(b)]}
