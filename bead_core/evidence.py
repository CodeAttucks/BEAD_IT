"""Conservative evidence inventory rules; not regulatory determinations."""
from bead_core.pilot import recommendation

VERSION = "evidence-inventory-2"
REQUIRED = {
    "executive": {"award", "obligation"},
    "construction": {"permit", "fiber"},
    "financial": {"award", "obligation"},
    "compliance": {"obligation", "evidence", "ehp"},
    "procurement": {"subgrantee", "obligation"},
    "risk_security": {"evidence"},
    "sales": {"bsl", "cai"},
    "customer_service": {"evidence"},
}

def evaluate(agent, kinds):
    kinds = tuple(kinds)
    missing = sorted(REQUIRED[agent] - set(kinds))
    base = recommendation(agent, len(kinds))
    if missing:
        return base + " Required review inputs absent from sampled grant inventory: " + ", ".join(missing) + ". Collect or confirm applicability."
    return base + " Review input categories present in sample; content, currency and applicability are not validated."
