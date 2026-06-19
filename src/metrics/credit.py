"""Credit-quality metrics."""
from typing import Optional

from ..data import Fundamentals


def net_debt_ebitda(f: Fundamentals) -> Optional[float]:
    if f.total_debt is None or f.cash is None or not f.ebitda:
        return None
    return (f.total_debt - f.cash) / f.ebitda


def coverage(f: Fundamentals) -> Optional[float]:
    """FCF / dividends paid. >1.0x means the distribution is covered by free cash."""
    fcf = f.free_cash_flow
    if fcf is None or not f.dividends_paid:
        return None
    return fcf / f.dividends_paid
