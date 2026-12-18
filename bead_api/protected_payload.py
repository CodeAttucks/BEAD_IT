"""Protect new JSON payloads; legacy synthetic rows remain readable."""
import json
from cryptography.exceptions import InvalidTag
from fastapi import HTTPException
from bead_api.field_crypto import seal, unseal

def encode_payload(value, tenant, record, field):
    try:
        return json.dumps({"encrypted_payload": seal(value, tenant, record, field)})
    except (ValueError, TypeError):
        raise HTTPException(503, "Field encryption unavailable") from None

def decode_payload(value, tenant, record, field):
    if not isinstance(value, dict):
        raise HTTPException(503, "Stored payload unavailable")
    if "encrypted_payload" not in value:
        if value.get("synthetic") is True:
            return value
        raise HTTPException(503, "Stored payload unavailable")
    try:
        if set(value) != {"encrypted_payload"}:
            raise ValueError()
        decoded = unseal(value["encrypted_payload"], tenant, record, field)
        if not isinstance(decoded, dict):
            raise ValueError()
        return decoded
    except (ValueError, TypeError, InvalidTag):
        raise HTTPException(503, "Stored payload unavailable") from None
