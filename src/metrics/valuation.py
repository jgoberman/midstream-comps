"""Per-ticker valuation metrics.

Each function takes a Fundamentals snapshot and returns a float, or None when
any input is missing / zero (zero divisors are rejected to avoid inf/NaN
contaminating the peer panel). Direction of attractiveness varies by metric —
the scoring layer handles sign alignment.
"""
from typing import Optional

from ..data import Fundamentals


def ev_ebitda(f: Fundamentals) -> Optional[float]:
    ev = f.enterprise_value
    if ev is None or not f.ebitda:
        return None
    return ev / f.ebitda


def p_fcf(f: Fundamentals) -> Optional[float]:
    fcf = f.free_cash_flow
    if f.market_cap is None or not fcf:
        return None
    return f.market_cap / fcf


def fcf_yield(f: Fundamentals) -> Optional[float]:
    fcf = f.free_cash_flow
    if fcf is None or not f.market_cap:
        return None
    return fcf / f.market_cap


def dividend_yield(f: Fundamentals) -> Optional[float]:
    if f.dividend_per_share is None or not f.price:
        return None
    return f.dividend_per_share / f.price
