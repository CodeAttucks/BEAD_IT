import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import pytest

GUARD = Path(__file__).resolve().parents[1] / "deployment" / "acceptance_guard.py"
FIXTURE_CREDENTIAL = uuid4().hex


def database_url(host, database, scheme="postgresql"):
    return f"{scheme}://user:{FIXTURE_CREDENTIAL}@{host}:5432/{database}"


SAFE = database_url("acceptance-db", "beadit_acceptance", "postgresql+psycopg")

@pytest.mark.parametrize("key", ["DATABASE_URL", "TEST_ADMIN_DATABASE_URL"])
@pytest.mark.parametrize("unsafe", ["", database_url("db", "beadit"), database_url("acceptance-db", "beadit")])
def test_guard_rejects_unsafe_database(key, unsafe):
    env = dict(os.environ, DATABASE_URL=SAFE, TEST_ADMIN_DATABASE_URL=SAFE)
    env[key] = unsafe
    result = subprocess.run([sys.executable, str(GUARD), sys.executable, "-c", "print('executed')"], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert key in result.stderr
    assert "executed" not in result.stdout
    assert FIXTURE_CREDENTIAL not in result.stderr

def test_guard_allows_isolated_database():
    env = dict(os.environ, DATABASE_URL=SAFE, TEST_ADMIN_DATABASE_URL=SAFE)
    result = subprocess.run([sys.executable, str(GUARD), sys.executable, "-c", "print('executed')"], env=env, capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout.strip() == "executed"
