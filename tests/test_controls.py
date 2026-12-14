from decimal import Decimal

import pytest

from bead_core.controls import (
    budget_variance,
    coverage_percent,
    is_ai_recommendation_approved,
    tenant_access,
)


def test_budget_variance_returns_remaining_budget():
    assert budget_variance(Decimal("200"), Decimal("150")) == Decimal("50")


def test_budget_variance_is_negative_when_over_budget():
    assert budget_variance(Decimal("100"), Decimal("125")) == Decimal("-25")


def test_budget_variance_accepts_zero_amounts():
    assert budget_variance(Decimal("0"), Decimal("0")) == Decimal("0")


def test_budget_variance_rejects_negative_budget():
    with pytest.raises(ValueError, match="finite and nonnegative"):
        budget_variance(Decimal("-1"), Decimal("0"))


def test_budget_variance_rejects_negative_actual():
    with pytest.raises(ValueError, match="finite and nonnegative"):
        budget_variance(Decimal("1"), Decimal("-1"))


def test_budget_variance_rejects_nan_budget():
    with pytest.raises(ValueError, match="finite and nonnegative"):
        budget_variance(Decimal("NaN"), Decimal("0"))


def test_budget_variance_rejects_infinite_actual():
    with pytest.raises(ValueError, match="finite and nonnegative"):
        budget_variance(Decimal("1"), Decimal("Infinity"))


def test_coverage_percent_at_zero():
    assert coverage_percent(0, 10) == Decimal("0")


def test_coverage_percent_for_partial_completion():
    assert coverage_percent(1, 4) == Decimal("25")


def test_coverage_percent_at_full_completion():
    assert coverage_percent(8, 8) == Decimal("100")


def test_coverage_percent_rejects_zero_total():
    with pytest.raises(ValueError, match="Invalid coverage counts"):
        coverage_percent(0, 0)


def test_coverage_percent_rejects_negative_total():
    with pytest.raises(ValueError, match="Invalid coverage counts"):
        coverage_percent(0, -1)


def test_coverage_percent_rejects_negative_completed_count():
    with pytest.raises(ValueError, match="Invalid coverage counts"):
        coverage_percent(-1, 10)


def test_coverage_percent_rejects_completed_above_total():
    with pytest.raises(ValueError, match="Invalid coverage counts"):
        coverage_percent(11, 10)


def test_tenant_access_allows_same_tenant():
    assert tenant_access("tenant-a", "tenant-a") is True


def test_tenant_access_denies_different_tenants():
    assert tenant_access("tenant-a", "tenant-b") is False


def test_tenant_access_denies_empty_actor_tenant():
    assert tenant_access("", "tenant-a") is False


def test_tenant_access_denies_empty_resource_tenant():
    assert tenant_access("tenant-a", "") is False


def test_ai_recommendation_requires_complete_human_approval_record():
    assert is_ai_recommendation_approved(
        human_approved=True,
        source_evidence="evidence-123",
        model_version="model-1",
        rationale="Recommendation supported by evidence",
    ) is True


def test_ai_recommendation_is_not_approved_without_human_approval():
    assert is_ai_recommendation_approved(
        human_approved=False,
        source_evidence="evidence-123",
        model_version="model-1",
        rationale="Recommendation supported by evidence",
    ) is False


def test_ai_recommendation_is_not_approved_without_source_evidence():
    assert is_ai_recommendation_approved(
        human_approved=True,
        source_evidence=" ",
        model_version="model-1",
        rationale="Recommendation supported by evidence",
    ) is False


def test_ai_recommendation_is_not_approved_without_model_version():
    assert is_ai_recommendation_approved(
        human_approved=True,
        source_evidence="evidence-123",
        model_version="",
        rationale="Recommendation supported by evidence",
    ) is False


def test_ai_recommendation_is_not_approved_without_rationale():
    assert is_ai_recommendation_approved(
        human_approved=True,
        source_evidence="evidence-123",
        model_version="model-1",
        rationale="",
    ) is False
