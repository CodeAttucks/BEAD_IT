"""Bounded deterministic pilot calculations; no external actions."""
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

VERSION = "deterministic-1"
Agent = Literal["executive", "construction", "financial", "compliance", "procurement", "risk_security", "sales", "customer_service"]
GUIDANCE = {
    "executive": "Review portfolio exceptions and prepare an executive briefing.",
    "construction": "Review milestone dependencies and forecast completion.",
    "financial": "Reconcile forecast expenditure against approved budget.",
    "compliance": "Verify evidence against applicable authoritative requirements.",
    "procurement": "Review vendor evidence and obtain independent approval.",
    "risk_security": "Validate risk exposure and prioritize remediation.",
    "sales": "Review opportunity suitability before drafting outreach.",
    "customer_service": "Review support evidence and assign a human owner.",
}


def recommendation(agent: Agent, evidence_count: int) -> str:
    return GUIDANCE[agent] + (" No evidence available; collect evidence first." if not evidence_count else f" Review {evidence_count} registered evidence records; conclusions remain unverified.")


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    premises: int = Field(ge=1, le=10000000)
    take_rate: Decimal = Field(ge=0, le=1, max_digits=7, decimal_places=6)
    monthly_arpu: Decimal = Field(ge=0, le=10000, max_digits=9, decimal_places=2)
    annual_opex: Decimal = Field(ge=0, le=10000000000, max_digits=14, decimal_places=2)
    capex: Decimal = Field(ge=0, le=10000000000, max_digits=14, decimal_places=2)
    discount_rate: Decimal = Field(ge=0, le=1, max_digits=7, decimal_places=6)
    years: int = Field(ge=1, le=30)


def forecast(s: Scenario) -> dict:
    revenue = Decimal(s.premises) * s.take_rate * s.monthly_arpu * 12
    surplus = revenue - s.annual_opex
    npv = -s.capex + sum((surplus / (1 + s.discount_rate) ** year for year in range(1, s.years + 1)), Decimal(0))
    def money(value):
        return str(value.quantize(Decimal("0.01")))
    return {"annual_revenue": money(revenue), "annual_operating_surplus": money(surplus),
            "npv": money(npv), "simple_payback_years": money(s.capex / surplus) if surplus > 0 else None,
            "assumptions": s.model_dump(mode="json"), "method": "constant annual cash flow; excludes taxes, financing and ramp-up"}
