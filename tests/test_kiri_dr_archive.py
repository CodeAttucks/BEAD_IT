import secrets
import tarfile
import tempfile
import unittest
from pathlib import Path
from cryptography.exceptions import InvalidTag
from deployment.kiri_dr_archive import encrypt, decrypt, pack, unpack, VOLUMES, validate_members, failure_message, ArchiveValidationError

PASSWORD = secrets.token_hex(32)


class ArchiveTests(unittest.TestCase):
    def test_authenticated_roundtrip_and_rejection(self):
        data = encrypt(b"synthetic backup", PASSWORD)
        self.assertEqual(decrypt(data, PASSWORD), b"synthetic backup")
        with self.assertRaises(InvalidTag):
            decrypt(data, PASSWORD + "x")
        with self.assertRaises(InvalidTag):
            decrypt(data[:-1] + bytes([data[-1] ^ 1]), PASSWORD)

    def test_volume_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory) / "source", Path(directory) / "target"
            for folder in VOLUMES:
                (source / folder).mkdir(parents=True)
                (target / folder).mkdir(parents=True)
            (target / "secrets").mkdir()
            for name in ("app-db", "identity-db"):
                (source / name / "PG_VERSION").write_text("16")
            (source / "public-tls" / "fullchain.pem").write_text("synthetic only")
            key = source / "public-tls" / "privkey.pem"
            key.write_text("synthetic only")
            key.chmod(0o600)
            (source / "acme" / "archive").mkdir()
            (source / "acme" / "archive" / "cert").write_text("synthetic")
            (source / "acme" / "latest").symlink_to("archive/cert")
            data = pack(source, b"synthetic env", {"commit": "synthetic"})
            unpack(data, target)
            self.assertEqual((target / "secrets/deployment.env").read_bytes(), b"synthetic env")
            self.assertEqual((target / "acme/latest").read_text(), "synthetic")
            with self.assertRaises(ValueError):
                unpack(data, target)
            (source / "app-db/postmaster.pid").write_text("123")
            with self.assertRaises(ValueError):
                pack(source, b"synthetic", {})

    def test_failure_diagnostics_do_not_expose_archive_data(self):
        secret_marker = secrets.token_hex(32)
        cases = [
            (InvalidTag(secret_marker), "authentication failed"),
            (PermissionError(13, secret_marker, secret_marker), "errno 13"),
            (tarfile.ReadError(secret_marker), "archive format"),
            (ValueError(secret_marker), "ValueError"),
            (ArchiveValidationError("Archive size limit"), "Archive size limit"),
        ]
        for exc, expected in cases:
            with self.subTest(kind=type(exc).__name__):
                report = failure_message(exc)
                self.assertIn(expected, report)
                self.assertNotIn(secret_marker, report)

    def test_reject_unsafe_archive_entries(self):
        for name, target in (("../escape", None), ("app-db/bad", "../../outside"),
                             ("acme/bad", "../secrets/deployment.env"), ("/etc/passwd", None)):
            with self.subTest(name=name):
                member = tarfile.TarInfo(name)
                if target:
                    member.type = tarfile.SYMTYPE
                    member.linkname = target
                with self.assertRaises(ValueError):
                    validate_members([member])


if __name__ == "__main__":
    unittest.main()
