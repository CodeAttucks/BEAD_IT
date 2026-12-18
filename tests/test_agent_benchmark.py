"""Contract benchmarks, not empirical recommendation accuracy."""
import pytest
from bead_core.pilot import recommendation

CASES = [
    ("executive", "portfolio exceptions"),
    ("construction", "milestone dependencies"),
    ("financial", "approved budget"),
    ("compliance", "authoritative requirements"),
    ("procurement", "independent approval"),
    ("risk_security", "prioritize remediation"),
    ("sales", "opportunity suitability"),
    ("customer_service", "human owner"),
]

@pytest.mark.parametrize("agent,expected", CASES)
@pytest.mark.parametrize("count", [0, 1, 50])
def test_advisory_contract(agent, expected, count):
    result = recommendation(agent, count)
    assert expected in result
    assert result == recommendation(agent, count)
    if count == 0:
        assert "No evidence available" in result
    else:
        assert f"{count} registered evidence records" in result
        assert "conclusions remain unverified" in result
