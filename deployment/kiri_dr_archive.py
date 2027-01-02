"""Offline encrypted archive for the isolated synthetic Kiri TLS pilot."""
import base64
import io
import json
import os
import posixpath
import secrets
import sys
import tarfile
from pathlib import Path, PurePosixPath

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC = b"BEADIT-KIRI-DR1\0"
VOLUMES = ("app-db", "identity-db", "realm-import", "edge-data",
           "edge-config", "public-tls", "acme")
MAX_ARCHIVE = 256 * 1024**2
MAX_EXPANDED = 6 * 1024**3
MAX_MEMBERS = 100000


class ArchiveValidationError(ValueError):
    """Fixed messages only; never include member names or archive data."""


class BoundedBuffer(io.BytesIO):
    def write(self, data):
        if self.tell() + len(data) > MAX_ARCHIVE:
            raise ArchiveValidationError("Archive size limit")
        return super().write(data)


def derive(password, salt):
    if not isinstance(password, str) or not 32 <= len(password) <= 128 or not all(
        33 <= ord(c) <= 126 for c in password
    ):
        raise ArchiveValidationError("Invalid recovery passphrase format")
    return Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode("ascii"))


def encrypt(data, password):
    if len(data) > MAX_ARCHIVE:
        raise ArchiveValidationError("Archive size limit")
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    header = MAGIC + salt + nonce
    return header + AESGCM(derive(password, salt)).encrypt(nonce, data, header)


def decrypt(data, password):
    size = len(MAGIC) + 28
    if not data.startswith(MAGIC) or not size + 16 <= len(data) <= MAX_ARCHIVE + size + 16:
        raise ArchiveValidationError("Invalid archive header or size")
    salt = data[len(MAGIC):len(MAGIC)+16]
    nonce = data[len(MAGIC)+16:size]
    return AESGCM(derive(password, salt)).decrypt(nonce, data[size:], data[:size])


def validate_members(members):
    roots = set(VOLUMES) | {"secrets"}
    seen = set()
    total = 0
    if len(members) > MAX_MEMBERS:
        raise ArchiveValidationError("Too many archive entries")
    for member in members:
        path = PurePosixPath(member.name)
        parts = path.parts
        if (not parts or path.is_absolute() or ".." in parts
                or parts[0] not in roots or member.name in seen):
            raise ArchiveValidationError("Unsafe archive entry")
        seen.add(member.name)
        total += member.size
        if total > MAX_EXPANDED:
            raise ArchiveValidationError("Archive expansion limit")
        if len(parts) == 1 and not member.isdir():
            raise ArchiveValidationError("Invalid volume root")
        if not (member.isdir() or member.isreg() or member.issym() or member.islnk()):
            raise ArchiveValidationError("Unsupported archive entry")
        if member.issym() or member.islnk():
            target = member.linkname
            if posixpath.isabs(target):
                raise ArchiveValidationError("Absolute link")
            base = posixpath.dirname(member.name) if member.issym() else ""
            normalized = posixpath.normpath(posixpath.join(base, target))
            if normalized.split("/")[0] != parts[0]:
                raise ArchiveValidationError("Cross-volume or escaping link")
        if parts[0] == "secrets" and member.name not in (
            "secrets", "secrets/deployment.env", "secrets/metadata.json"
        ):
            raise ArchiveValidationError("Unexpected secrets entry")
    if not roots.issubset(seen) or not {
        "secrets/deployment.env", "secrets/metadata.json",
        "app-db/PG_VERSION", "identity-db/PG_VERSION",
        "public-tls/fullchain.pem", "public-tls/privkey.pem",
    }.issubset(seen):
        raise ArchiveValidationError("Required archive contents missing")


def add_bytes(archive, name, value):
    member = tarfile.TarInfo(name)
    member.mode = 0o600
    member.size = len(value)
    archive.addfile(member, io.BytesIO(value))


def pack(source, env_bytes, metadata):
    buffer = BoundedBuffer()
    with tarfile.open(fileobj=buffer, mode="w:gz", dereference=False) as archive:
        for name in VOLUMES:
            root = source / name
            if not root.is_dir():
                raise ArchiveValidationError("Missing source volume")
            if name in ("app-db", "identity-db"):
                if (root / "PG_VERSION").read_text().strip() != "16" or (root / "postmaster.pid").exists():
                    raise ArchiveValidationError("Expected stopped PostgreSQL 16 database")
            archive.add(root, arcname=name)
        directory = tarfile.TarInfo("secrets")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o700
        archive.addfile(directory)
        add_bytes(archive, "secrets/deployment.env", env_bytes)
        add_bytes(archive, "secrets/metadata.json", json.dumps(metadata).encode())
    result = buffer.getvalue()
    with tarfile.open(fileobj=io.BytesIO(result), mode="r:gz") as archive:
        validate_members(archive.getmembers())
    return result


def validated_members(archive):
    # Fail closed on the complete authenticated member list before extraction.
    members = archive.getmembers()
    validate_members(members)
    return members


def restore_filter(member, path):
    # Apply data-filter path/link/type checks, then retain tar-filter ownership
    # and safe mode bits required for physical PostgreSQL volume restoration.
    tarfile.data_filter(member, path)
    return tarfile.tar_filter(member, path)


def unpack(data, target):
    for name in (*VOLUMES, "secrets"):
        root = target / name
        if not root.is_dir() or any(root.iterdir()):
            raise ArchiveValidationError("Restore requires fresh empty volumes")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        archive.extractall(target, members=validated_members(archive),
                           filter=restore_filter, numeric_owner=True)
    # Do not allow the credentials or serving private key to gain permissions.
    for name in ("secrets/deployment.env", "secrets/metadata.json", "public-tls/privkey.pem"):
        if (target / name).stat().st_mode & 0o077:
            raise ArchiveValidationError("Insecure restored secret permissions")


def main():
    request = json.load(sys.stdin)
    password = request["password"]
    artifact = Path("/kiri-recovery.enc")
    if request["mode"] == "backup":
        archive = pack(Path("/snapshot"), base64.b64decode(request["env"], validate=True),
                       request["metadata"])
        encrypted = encrypt(archive, password)
        # Match the authenticated encryption round trip before writing.
        if decrypt(encrypted, password) != archive:
            raise ArchiveValidationError("Encryption roundtrip failed")
        fd = os.open(artifact, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(encrypted)
        print("PASS: authenticated encrypted snapshot created")
    elif request["mode"] == "restore":
        if artifact.stat().st_size > MAX_ARCHIVE + 128:
            raise ArchiveValidationError("Archive size limit")
        # Authenticate every byte before unpacking any secrets.
        data = decrypt(artifact.read_bytes(), password)
        print("PASS: encrypted archive authentication", flush=True)
        unpack(data, Path("/restore"))
        print("PASS: archive authenticated and restored into fresh volumes")
    else:
        raise ArchiveValidationError("Unknown operation")


def failure_message(exc):
    """Summarize a failed stage without printing raw exceptions or paths."""
    if isinstance(exc, InvalidTag):
        return "archive authentication failed (incorrect passphrase or altered archive)"
    if isinstance(exc, ArchiveValidationError):
        # All messages are fixed strings defined here, never archive contents.
        return "archive validation: " + str(exc)
    if isinstance(exc, tarfile.FilterError):
        return "archive extraction policy: " + type(exc).__name__
    if isinstance(exc, (tarfile.TarError, EOFError)):
        return "archive format: " + type(exc).__name__
    if isinstance(exc, OSError):
        return "archive filesystem operation: " + type(exc).__name__ + " (errno " + str(exc.errno) + ")"
    # Only exception type; no path, payload, key, or underlying message.
    return "isolated archive operation: " + type(exc).__name__


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL: " + failure_message(exc), file=sys.stderr)
        sys.exit(1)
