import base64
import json
import pytest
from fastapi import HTTPException
from bead_api.protected_payload import encode_payload, decode_payload

def test_rotation_and_recovery(monkeypatch):
    keys = json.dumps({"old":base64.b64encode(b"a"*32).decode(),"new":base64.b64encode(b"b"*32).decode()})
    monkeypatch.setenv("PILOT_FIELD_KEYS",keys)
    monkeypatch.setenv("PILOT_FIELD_KEY_VERSION","old")
    old=json.loads(encode_payload({"synthetic":True,"notes":"old"},"t","r","commercial.payload"))
    monkeypatch.setenv("PILOT_FIELD_KEY_VERSION","new")
    new=json.loads(encode_payload({"synthetic":True,"notes":"new"},"t","r2","commercial.payload"))
    assert new["encrypted_payload"]["v"]=="new"
    monkeypatch.delenv("PILOT_FIELD_KEYS")
    with pytest.raises(HTTPException) as exc:
        decode_payload(old,"t","r","commercial.payload")
    assert exc.value.status_code==503
    monkeypatch.setenv("PILOT_FIELD_KEYS",keys)
    assert decode_payload(old,"t","r","commercial.payload")["notes"]=="old"
    assert decode_payload(new,"t","r2","commercial.payload")["notes"]=="new"
    with pytest.raises(HTTPException):
        decode_payload(old,"other","r","commercial.payload")
    with pytest.raises(HTTPException):
        decode_payload(old,"t","r2","commercial.payload")

def test_legacy_read_compatibility():
    legacy={"synthetic":True,"notes":"legacy"}
    assert decode_payload(legacy,"t","r","commercial.payload")==legacy
    with pytest.raises(HTTPException):
        decode_payload({"notes":"unmarked"},"t","r","commercial.payload")
