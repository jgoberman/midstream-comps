import math

from src.data import Fundamentals
from src.metrics import valuation, credit


def fund(**overrides) -> Fundamentals:
    base = dict(
        ticker="X", price=50.0, shares_outstanding=1e9,
        market_cap=50e9, total_debt=20e9, cash=2e9, ebitda=6e9,
        operating_cash_flow=5e9, capex=2e9,
        dividends_paid=1.5e9, dividend_per_share=2.0,
    )
    base.update(overrides)
    return Fundamentals(**base)


def test_enterprise_value():
    assert fund().enterprise_value == 50e9 + 20e9 - 2e9


def test_free_cash_flow_subtracts_positive_capex():
    assert fund().free_cash_flow == 5e9 - 2e9


def test_ev_ebitda():
    assert valuation.ev_ebitda(fund()) == (50e9 + 20e9 - 2e9) / 6e9


def test_ev_ebitda_returns_none_on_missing_ebitda():
    assert valuation.ev_ebitda(fund(ebitda=None)) is None


def test_ev_ebitda_rejects_zero_divisor():
    assert valuation.ev_ebitda(fund(ebitda=0)) is None


def test_p_fcf():
    assert valuation.p_fcf(fund()) == 50e9 / 3e9


def test_fcf_yield_is_reciprocal_of_p_fcf():
    f = fund()
    assert math.isclose(valuation.fcf_yield(f) * valuation.p_fcf(f), 1.0)


def test_dividend_yield():
    assert valuation.dividend_yield(fund()) == 2.0 / 50.0


def test_net_debt_ebitda():
    assert credit.net_debt_ebitda(fund()) == (20e9 - 2e9) / 6e9


def test_coverage():
    assert credit.coverage(fund()) == 3e9 / 1.5e9


def test_coverage_returns_none_when_dividends_missing():
    assert credit.coverage(fund(dividends_paid=None)) is None
