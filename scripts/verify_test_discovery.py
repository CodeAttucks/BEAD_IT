"""Fail closed when the BEAD_IT test inventory is missing from Git."""
import subprocess
from pathlib import Path

REQUIRED = {
    'scripts/verify_test_discovery.py',
    'tests/test_database_integrity.py', 'tests/test_verify_test_discovery.py',
    'tests/test_pilot.py', 'tests/test_security_defect005.py', 'tests/test_controls.py', 'tests/test_executive.py',
    'tests/test_oidc_security.py', 'tests/test_request_limits.py',
    'tests/test_financial_acceptance.py', 'tests/test_evidence_inventory.py',
    'tests/test_error_redaction.py', 'tests/test_agent_benchmark.py',
    'tests/test_field_crypto.py', 'tests/test_worker_retry.py',
    'scripts/test-authenticated-session.mjs', 'scripts/pilot-session-fixture.mjs',
    'scripts/test-pilot-session.mjs', 'scripts/recovery-drill.sh',
    'tests/test_kiri_trusted_tls.py', 'scripts/test-trusted-tls-session.mjs',
    'tests/test_payload_recovery.py', 'tests/test_two_tenant_acceptance.py',
    'tests/test_advisory_acceptance.py',
    'tests/test_tenant_api.py', 'requirements.txt', 'requirements-dev.txt',
}

def main():
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z']).decode().split('\0'))
    missing = sorted(p for p in REQUIRED if p not in tracked or not Path(p).is_file())
    if missing:
        raise SystemExit('Missing tracked application files: ' + ', '.join(missing))
    print('Required tracked application files verified.')

if __name__ == '__main__':
    main()
