"""AEAD envelopes; keys are supplied externally, never persisted with ciphertext."""
import base64
import json
import os
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def _key(version):
    try:
        key = base64.b64decode(json.loads(os.environ["PILOT_FIELD_KEYS"])[version], validate=True)
        if len(key) != 32:
            raise ValueError()
        return key
    except (KeyError, ValueError, TypeError):
        raise ValueError("Field encryption key unavailable") from None


def _aad(tenant, record, field, version):
    return json.dumps([str(tenant), str(record), field, version], separators=(",", ":")).encode()


def seal(value, tenant, record, field):
    version = os.environ.get("PILOT_FIELD_KEY_VERSION")
    if not version:
        raise ValueError("Field encryption version unavailable")
    nonce = secrets.token_bytes(12)
    data = json.dumps(value, separators=(",", ":")).encode()
    ciphertext = AESGCM(_key(version)).encrypt(nonce, data, _aad(tenant, record, field, version))
    return {"v": version, "sealed": base64.b64encode(nonce + ciphertext).decode("ascii")}


def unseal(envelope, tenant, record, field):
    if not isinstance(envelope, dict) or set(envelope) != {"v", "sealed"}:
        raise ValueError("Invalid encrypted field envelope")
    version = envelope["v"]
    if not isinstance(version, str) or not version or not isinstance(envelope["sealed"], str):
        raise ValueError("Invalid encrypted field envelope")
    data = base64.b64decode(envelope["sealed"], validate=True)
    if len(data) < 28:
        raise ValueError("Invalid encrypted field envelope")
    return json.loads(AESGCM(_key(version)).decrypt(data[:12], data[12:], _aad(tenant, record, field, version)))
