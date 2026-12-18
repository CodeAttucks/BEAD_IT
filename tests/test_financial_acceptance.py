from decimal import Decimal
import pytest
from bead_core.pilot import Scenario, forecast

@pytest.mark.parametrize("rate,expected", [("0","2100000.00"),("0.08","-3525760.81")])
def test_reference_discounted_cashflow(rate,expected):
    s=Scenario(premises=10000,take_rate="0.45",monthly_arpu="65",annual_opex="1800000",capex="15000000",discount_rate=rate,years=10)
    r=forecast(s)
    assert r["annual_revenue"]=="3510000.00"
    assert r["annual_operating_surplus"]=="1710000.00"
    # Independent annuity formula, rather than the implementation's yearly sum.
    d=Decimal(rate)
    factor=Decimal(10) if not d else (1-(1+d)**-10)/d
    assert Decimal(r["npv"]) == (Decimal(1710000)*factor-15000000).quantize(Decimal(".01"))
    assert r["simple_payback_years"]=="8.77"

def test_break_even_no_payback():
    s=Scenario(premises=100,take_rate=1,monthly_arpu=10,annual_opex=12000,capex=100,discount_rate=0,years=1)
    assert forecast(s)["simple_payback_years"] is None
