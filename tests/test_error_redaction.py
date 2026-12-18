from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from bead_api import database

def test_database_parameters_hidden():
    assert database.engine.hide_parameters is True

def test_database_exception_sanitized(monkeypatch):
    class BrokenSession:
        def __enter__(self):
            raise SQLAlchemyError("synthetic-sensitive-marker")
        def __exit__(self,*args):
            return False
    monkeypatch.setattr(database,"SessionLocal",BrokenSession)
    with pytest.raises(HTTPException) as exc:
        next(database.get_tenant_session(SimpleNamespace(tenant_id=uuid4())))
    assert exc.value.status_code == 503
    assert exc.value.detail == "Database temporarily unavailable"
    assert exc.value.__suppress_context__
