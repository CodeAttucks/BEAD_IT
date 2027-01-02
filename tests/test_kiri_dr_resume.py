"""Regression tests for authenticated resume baselines and safe volume probes."""
import copy
import json
from pathlib import Path
import unittest

from deployment.kiri_dr_verify import TABLES, validate_metadata

ROOT = Path(__file__).resolve().parents[1]


def synthetic_metadata():
    identities = ("realm", "user_entity", "user_attribute", "user_role_mapping",
                  "keycloak_role", "credential", "client", "component", "component_config")
    def digests(tables):
        return json.dumps({name: [2, "b" * 64] for name in tables})
    return {
        "worktree_commit": "a" * 40,
        "recovery_point_utc": "2027-01-02T04:00:00.1234567Z",
        "images": {name: "sha256:" + "c" * 64 for name in
                   ("edge", "frontend", "api", "worker", "identity", "db", "identity-db")},
        "app_digest": digests(TABLES),
        "identity_digest": digests(identities),
        "jwks": {"keys": [{"kid": "synthetic-only"}]},
        "not_for_output": "synthetic-only",
    }


class ResumeTests(unittest.TestCase):
    def test_baseline_preserved_and_minimized(self):
        original = synthetic_metadata()
        selected = validate_metadata(original)
        self.assertEqual(selected["app_digest"], original["app_digest"])
        self.assertEqual(selected["identity_digest"], original["identity_digest"])
        self.assertEqual(selected["images"], original["images"])
        self.assertNotIn("jwks", selected)
        self.assertNotIn("not_for_output", selected)

    def test_invalid_archived_baselines_rejected(self):
        candidates = []
        metadata = synthetic_metadata()
        bad = copy.deepcopy(metadata)
        bad["images"]["db"] = "postgres:latest"
        candidates.append(bad)
        bad = copy.deepcopy(metadata)
        bad["app_digest"] = "{}"
        candidates.append(bad)
        bad = copy.deepcopy(metadata)
        digests = json.loads(bad["identity_digest"])
        digests["realm"] = [-1, "a" * 64]
        bad["identity_digest"] = json.dumps(digests)
        candidates.append(bad)
        bad = copy.deepcopy(metadata)
        bad["recovery_point_utc"] = "2027-01-02T04:00:00"
        candidates.append(bad)
        for candidate in candidates:
            with self.assertRaises(ValueError):
                validate_metadata(candidate)

    def test_wrapper_uses_successful_volume_listing(self):
        wrapper = (ROOT / "scripts/backup-restore-kiri-tls.ps1").read_text()
        self.assertIn("ParameterSetName='Resume'", wrapper)
        self.assertIn("'volume','ls','--format','{{.Name}}'", wrapper)
        self.assertNotIn("volume inspect $volume --format", wrapper)
        self.assertIn("$existingVolumes -ccontains $volume", wrapper)
        self.assertIn("$maintenanceSeconds = $null", wrapper)
        self.assertIn("$archiveMetadata.app_digest", wrapper)
        self.assertIn("$archiveMetadata.identity_digest", wrapper)
        self.assertIn("$attempt.ExitCode", wrapper)
        self.assertIn("no source shutdown or new backup", wrapper)


if __name__ == "__main__":
    unittest.main()
