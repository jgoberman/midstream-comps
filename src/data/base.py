"""DataProvider interface + normalized Fundamentals dataclass.

Concrete providers (yfinance, FMP, EIA, ...) implement DataProvider and return
a Fundamentals snapshot per ticker. The metric and scoring layers consume only
Fundamentals, so swapping data sources is a one-class change.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Fundamentals:
    """Point-in-time, TTM snapshot for a single ticker.

    Convention: capex and dividends_paid are stored as positive magnitudes,
    regardless of the source's sign convention. That way FCF = OCF - capex
    is unambiguous and the coverage ratio is always positive when covered.
    """
    ticker: str
    price: Optional[float]
    shares_outstanding: Optional[float]
    market_cap: Optional[float]
    total_debt: Optional[float]
    cash: Optional[float]
    ebitda: Optional[float]
    operating_cash_flow: Optional[float]
    capex: Optional[float]
    dividends_paid: Optional[float]
    dividend_per_share: Optional[float]

    @property
    def enterprise_value(self) -> Optional[float]:
        if self.market_cap is None or self.total_debt is None or self.cash is None:
            return None
        return self.market_cap + self.total_debt - self.cash

    @property
    def free_cash_flow(self) -> Optional[float]:
        if self.operating_cash_flow is None or self.capex is None:
            return None
        return self.operating_cash_flow - self.capex

    def to_dict(self) -> dict:
        d = asdict(self)
        d["enterprise_value"] = self.enterprise_value
        d["free_cash_flow"] = self.free_cash_flow
        return d


class DataProvider(ABC):
    @abstractmethod
    def get_fundamentals(self, ticker: str) -> Fundamentals:
        ...
