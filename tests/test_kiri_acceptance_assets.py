from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_acceptance_compose_profile_uses_isolated_dev_dependencies():
    compose = (ROOT / "compose.yaml").read_text()
    dockerfile = (ROOT / "deployment" / "acceptance.Dockerfile").read_text()
    assert 'acceptance:' in compose
    assert 'profiles: ["acceptance"]' in compose
    assert "TEST_ADMIN_DATABASE_URL" in compose
    assert "requirements-dev.txt" in dockerfile
    assert "tests/test_deployment_acceptance.py" in dockerfile


def test_kiri_acceptance_script_checks_services_and_runs_real_database_suite():
    script = (ROOT / "scripts" / "accept-pilot.ps1").read_text()
    for required in (
        "--context kiri",
        "config",
        "Wait-Http",
        "well-known/openid-configuration",
        "--profile",
        "acceptance",
        "restart",
        "worker",
    ):
        assert required in script
    assert "down -v" not in script
    assert "volume prune" not in script


def test_kiri_today_checklist_requires_browser_and_tenant_acceptance():
    checklist = (ROOT / "docs" / "release" / "KIRI_TODAY_CHECKLIST.md").read_text()
    for required in ("pilot-1", "pilot-2", "logout", "Tenant A", "Tenant B",
                     "pending", "RTO/RPO", "NO-GO"):
        assert required in checklist
