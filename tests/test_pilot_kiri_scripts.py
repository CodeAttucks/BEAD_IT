from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

def test_pilot_scripts_target_kiri():
    for name in ("start-pilot.ps1", "stop-pilot.ps1"):
        script = (ROOT / "scripts" / name).read_text()
        commands = re.findall(r"^\s*docker\s+(.+)$", script, re.MULTILINE)
        assert commands
        assert all(cmd.startswith("--context kiri ") for cmd in commands)
        assert not re.search(r"\bkiri\s+share\b", script)

def test_start_preflight_precedes_build():
    script = (ROOT / "scripts" / "start-pilot.ps1").read_text()
    build = script.index("compose --env-file .env.pilot up")
    for check in ("kiri version", "kiri compose version", "kiri info", "kiri ps -a", "config --quiet"):
        assert script.index(check) < build

def test_stop_preserves_volumes():
    script = (ROOT / "scripts" / "stop-pilot.ps1").read_text()
    assert "compose --env-file .env.pilot down" in script
    assert "--volumes" not in script
    assert "prune" not in script
