import pytest
from bead_api.worker import retry_delay

@pytest.mark.parametrize("attempt,seconds", [(1,5),(2,10),(3,20)])
def test_retry_delay(attempt, seconds):
    assert retry_delay(attempt) == seconds

@pytest.mark.parametrize("attempt", [0,4,-1])
def test_retry_bound(attempt):
    with pytest.raises(ValueError):
        retry_delay(attempt)
