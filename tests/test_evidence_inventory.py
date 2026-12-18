import pytest
from bead_core.evidence import evaluate, REQUIRED

@pytest.mark.parametrize("agent", list(REQUIRED))
def test_missing(agent):
    result=evaluate(agent, [])
    assert "absent from sampled" in result
    assert all(kind in result for kind in REQUIRED[agent])

@pytest.mark.parametrize("agent", list(REQUIRED))
def test_present_not_verified(agent):
    result=evaluate(agent, sorted(REQUIRED[agent]))
    assert "content, currency and applicability are not validated" in result
    assert "absent from sampled" not in result
