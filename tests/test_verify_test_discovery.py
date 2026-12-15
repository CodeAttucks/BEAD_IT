import subprocess
import sys
from pathlib import Path
import pytest
from scripts.verify_test_discovery import REQUIRED

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'verify_test_discovery.py'

@pytest.mark.parametrize('scenario', ['complete', 'missing', 'untracked', 'deleted'])
def test_inventory(tmp_path, scenario):
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    for name in REQUIRED:
        if scenario == 'missing' and name == 'tests/test_tenant_api.py':
            continue
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('# fixture\n')
        if scenario != 'untracked' or name != 'tests/test_tenant_api.py':
            subprocess.run(['git', 'add', name], cwd=tmp_path, check=True)
    if scenario == 'deleted':
        (tmp_path / 'tests/test_tenant_api.py').unlink()
    result = subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp_path, capture_output=True, text=True)
    assert (result.returncode == 0) == (scenario == 'complete')
