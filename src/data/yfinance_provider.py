"""yfinance-backed DataProvider.

yfinance's field availability varies by ticker and by library version, so we
probe a list of candidate row labels on the cash-flow statement and fall back
gracefully when fields are missing. Missing fields are logged per ticker.
"""
import logging
from typing import Optional

import pandas as pd
import yfinance as yf

from .base import DataProvider, Fundamentals

logger = logging.getLogger(__name__)


_OCF_LABELS = ["Operating Cash Flow", "Total Cash From Operating Activities"]
_CAPEX_LABELS = ["Capital Expenditure", "Capital Expenditures"]
_DIV_PAID_LABELS = [
    "Cash Dividends Paid",
    "Common Stock Dividend Paid",
    "Dividends Paid",
]


def _first_match(df: pd.DataFrame, candidates: list) -> Optional[float]:
    if df is None or df.empty:
        return None
    for label in candidates:
        if label in df.index:
            row = df.loc[label].dropna()
            if not row.empty:
                return float(row.iloc[0])  # most recent reported period
    return None


def _safe_float(info: dict, key: str) -> Optional[float]:
    v = info.get(key)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class YFinanceProvider(DataProvider):
    def get_fundamentals(self, ticker: str) -> Fundamentals:
        tk = yf.Ticker(ticker)

        info: dict = {}
        try:
            info = tk.info or {}
        except Exception as e:
            logger.warning("yfinance .info failed for %s: %s", ticker, e)

        cashflow = pd.DataFrame()
        try:
            cashflow = tk.cashflow
        except Exception as e:
            logger.warning("yfinance .cashflow failed for %s: %s", ticker, e)

        raw_capex = _first_match(cashflow, _CAPEX_LABELS)
        raw_div = _first_match(cashflow, _DIV_PAID_LABELS)

        f = Fundamentals(
            ticker=ticker.upper(),
            price=_safe_float(info, "currentPrice") or _safe_float(info, "regularMarketPrice"),
            shares_outstanding=_safe_float(info, "sharesOutstanding"),
            market_cap=_safe_float(info, "marketCap"),
            total_debt=_safe_float(info, "totalDebt"),
            cash=_safe_float(info, "totalCash"),
            ebitda=_safe_float(info, "ebitda"),
            operating_cash_flow=_first_match(cashflow, _OCF_LABELS),
            capex=abs(raw_capex) if raw_capex is not None else None,
            dividends_paid=abs(raw_div) if raw_div is not None else None,
            dividend_per_share=_safe_float(info, "dividendRate"),
        )

        missing = [k for k, v in f.to_dict().items() if v is None]
        if missing:
            logger.warning("%s missing fields: %s", ticker, missing)

        return f
