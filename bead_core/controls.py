from decimal import Decimal


def budget_variance(budget: Decimal, actual: Decimal) -> Decimal:
    if (
        not budget.is_finite()
        or not actual.is_finite()
        or min(budget, actual) < 0
    ):
        raise ValueError("Budget and actual must be finite and nonnegative")
    return budget - actual


def coverage_percent(completed: int, total: int) -> Decimal:
    if total <= 0 or not 0 <= completed <= total:
        raise ValueError("Invalid coverage counts")
    return Decimal(completed) * 100 / Decimal(total)


def tenant_access(actor_tenant: str, resource_tenant: str) -> bool:
    return bool(
        actor_tenant
        and resource_tenant
        and actor_tenant == resource_tenant
    )


def is_ai_recommendation_approved(
    *,
    human_approved: bool,
    source_evidence: str,
    model_version: str,
    rationale: str,
) -> bool:
    """Require human approval and a complete audit record; fail closed."""
    return (
        human_approved is True
        and isinstance(source_evidence, str)
        and bool(source_evidence.strip())
        and isinstance(model_version, str)
        and bool(model_version.strip())
        and isinstance(rationale, str)
        and bool(rationale.strip())
    )
