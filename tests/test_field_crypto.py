import base64
import json
import pytest
from cryptography.exceptions import InvalidTag
from bead_api.field_crypto import seal, unseal


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setenv("PILOT_FIELD_KEYS", json.dumps({
        "1": base64.b64encode(b"a" * 32).decode(),
        "2": base64.b64encode(b"b" * 32).decode(),
    }))
    monkeypatch.setenv("PILOT_FIELD_KEY_VERSION", "1")


def test_roundtrip(keys):
    value = {"notes": "synthetic confidential value"}
    envelope = seal(value, "tenant", "record", "notes")
    assert value["notes"] not in json.dumps(envelope)
    assert unseal(envelope, "tenant", "record", "notes") == value
    assert seal(value, "tenant", "record", "notes") != envelope


@pytest.mark.parametrize("context", [("other", "record", "notes"), ("tenant", "other", "notes"), ("tenant", "record", "title")])
def test_context_binding(keys, context):
    envelope = seal("synthetic", "tenant", "record", "notes")
    with pytest.raises(InvalidTag):
        unseal(envelope, *context)


def test_tamper(keys):
    envelope = seal("synthetic", "tenant", "record", "notes")
    data = bytearray(base64.b64decode(envelope["sealed"]))
    data[-1] ^= 1
    envelope["sealed"] = base64.b64encode(data).decode()
    with pytest.raises(InvalidTag):
        unseal(envelope, "tenant", "record", "notes")


def test_rotation(keys, monkeypatch):
    old = seal("old", "tenant", "record", "notes")
    monkeypatch.setenv("PILOT_FIELD_KEY_VERSION", "2")
    new = seal("new", "tenant", "record", "notes")
    assert new["v"] == "2"
    assert unseal(old, "tenant", "record", "notes") == "old"
    assert unseal(new, "tenant", "record", "notes") == "new"


def test_missing_key(keys, monkeypatch):
    envelope = seal("synthetic", "tenant", "record", "notes")
    monkeypatch.delenv("PILOT_FIELD_KEYS")
    with pytest.raises(ValueError):
        seal("synthetic", "tenant", "record", "notes")
    with pytest.raises(ValueError):
        unseal(envelope, "tenant", "record", "notes")


@pytest.mark.parametrize("envelope", [None, [], {}, {"v": 1, "sealed": ""}, {"v": "1", "sealed": ""}, {"v": "1", "sealed": "!!!"}, {"v": "1", "sealed": "", "extra": True}])
def test_malformed_envelope(keys, envelope):
    with pytest.raises(ValueError):
        unseal(envelope, "tenant", "record", "notes")


def test_retired_key_fails_closed(keys, monkeypatch):
    old = seal("synthetic", "tenant", "record", "notes")
    monkeypatch.setenv("PILOT_FIELD_KEYS", json.dumps({"2": base64.b64encode(b"b" * 32).decode()}))
    with pytest.raises(ValueError, match="key unavailable"):
        unseal(old, "tenant", "record", "notes")
