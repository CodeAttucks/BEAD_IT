import os
from pathlib import Path
import subprocess
import sys

import pytest

GUARD = Path(__file__).resolve().parents[1] / "deployment" / "acceptance_guard.py"
SAFE = "postgresql+psycopg://user:synthetic@acceptance-db:5432/beadit_acceptance"

@pytest.mark.parametrize("key", ["DATABASE_URL", "TEST_ADMIN_DATABASE_URL"])
@pytest.mark.parametrize("unsafe", ["", "postgresql://user:synthetic@db:5432/beadit", "postgresql://user:synthetic@acceptance-db:5432/beadit"])
def test_guard_rejects_unsafe_database(key, unsafe):
    env = dict(os.environ, DATABASE_URL=SAFE, TEST_ADMIN_DATABASE_URL=SAFE)
    env[key] = unsafe
    result = subprocess.run([sys.executable, str(GUARD), sys.executable, "-c", "print('executed')"], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert key in result.stderr
    assert "executed" not in result.stdout
    assert "synthetic" not in result.stderr

def test_guard_allows_isolated_database():
    env = dict(os.environ, DATABASE_URL=SAFE, TEST_ADMIN_DATABASE_URL=SAFE)
    result = subprocess.run([sys.executable, str(GUARD), sys.executable, "-c", "print('executed')"], env=env, capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout.strip() == "executed"
