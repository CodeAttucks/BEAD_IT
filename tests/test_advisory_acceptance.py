"""Explicit expected missing categories, independent of implementation constants."""
import pytest
from bead_core.evidence import evaluate

@pytest.mark.parametrize("agent,kinds,missing", [
    ("executive",["award"],"obligation"),
    ("construction",["fiber"],"permit"),
    ("financial",["obligation"],"award"),
    ("compliance",["obligation","evidence"],"ehp"),
    ("procurement",["subgrantee"],"obligation"),
    ("risk_security",["award"],"evidence"),
    ("sales",["bsl"],"cai"),
    ("customer_service",["permit"],"evidence"),
])
def test_independent_missing_category(agent,kinds,missing):
    result=evaluate(agent,kinds)
    assert "Required review inputs absent from sampled grant inventory: "+missing+"." in result
    assert "Collect or confirm applicability" in result

@pytest.mark.parametrize("agent,kinds", [
    ("executive",["award","obligation"]),
    ("construction",["permit","fiber"]),
    ("financial",["award","obligation"]),
    ("compliance",["obligation","evidence","ehp"]),
    ("procurement",["subgrantee","obligation"]),
    ("risk_security",["evidence"]),
    ("sales",["bsl","cai"]),
    ("customer_service",["evidence"]),
])
def test_complete_inventory_not_verified(agent,kinds):
    result=evaluate(agent,kinds)
    assert "content, currency and applicability are not validated" in result
    assert "Required review inputs absent" not in result
