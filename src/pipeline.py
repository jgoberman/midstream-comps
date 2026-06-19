"""End-to-end orchestrator: config -> pull -> metrics -> scores -> ranked table.

Importing this module does NOT import yfinance; the provider is constructed
lazily inside `run()` only when no provider is passed in. That keeps the test
suite (which injects a mock provider) network- and dependency-free.
"""
import logging
from pathlib import Path
from typing import Optional

import pandas as pd
import yaml

from .data import DataProvider, Fundamentals
from .data.cache import CachedProvider
from .metrics import valuation, credit
from .scoring import relative

logger = logging.getLogger(__name__)

DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "peers.yaml"
DEFAULT_CACHE = Path(__file__).resolve().parents[1] / "data" / "cache"


def load_config(path: Optional[Path] = None) -> dict:
    with open(Path(path) if path else DEFAULT_CONFIG) as fh:
        return yaml.safe_load(fh)


def fundamentals_to_row(f: Fundamentals) -> dict:
    net_debt = None
    if f.total_debt is not None and f.cash is not None:
        net_debt = f.total_debt - f.cash
    return {
        "ticker": f.ticker,
        "price": f.price,
        "market_cap": f.market_cap,
        "enterprise_value": f.enterprise_value,
        "ebitda": f.ebitda,
        "fcf": f.free_cash_flow,
        "net_debt": net_debt,
        "ev_ebitda": valuation.ev_ebitda(f),
        "p_fcf": valuation.p_fcf(f),
        "fcf_yield": valuation.fcf_yield(f),
        "div_yield": valuation.dividend_yield(f),
        "net_debt_ebitda": credit.net_debt_ebitda(f),
        "coverage": credit.coverage(f),
    }


def run(config: Optional[dict] = None, provider: Optional[DataProvider] = None) -> pd.DataFrame:
    cfg = config or load_config()
    tickers = cfg["peers"]
    value_weights = cfg["value_weights"]
    credit_weights = cfg["credit_weights"]
    ttl = cfg.get("cache_ttl_hours", 24)

    if provider is None:
        from .data.yfinance_provider import YFinanceProvider
        provider = CachedProvider(YFinanceProvider(), DEFAULT_CACHE, ttl_hours=ttl)

    rows = []
    for t in tickers:
        try:
            f = provider.get_fundamentals(t)
            rows.append(fundamentals_to_row(f))
        except Exception as e:
            logger.error("pull failed for %s: %s", t, e)
            rows.append({"ticker": t})

    df = pd.DataFrame(rows).set_index("ticker")

    metric_cols = list(value_weights.keys()) + list(credit_weights.keys())
    z = relative.compute_zscores(df[metric_cols])

    value_z = relative.weighted_mean(z, value_weights)
    credit_z = relative.weighted_mean(z, credit_weights)

    z = z.rename(columns=lambda c: f"z_{c}")
    df = df.join(z)
    df["value_z"] = value_z
    df["credit_z"] = credit_z
    df["bucket"] = relative.bucket(value_z)

    return df
