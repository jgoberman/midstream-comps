"""End-to-end pipeline test with a mock provider — no network or yfinance needed."""
from src.data import DataProvider, Fundamentals
from src.pipeline import run


class MockProvider(DataProvider):
    def __init__(self, panel):
        self._panel = {row["ticker"]: row for row in panel}

    def get_fundamentals(self, ticker):
        return Fundamentals(**self._panel[ticker])


def _row(ticker, **overrides):
    base = dict(
        ticker=ticker, price=50.0, shares_outstanding=1e9,
        market_cap=50e9, total_debt=20e9, cash=2e9, ebitda=6e9,
        operating_cash_flow=5e9, capex=2e9,
        dividends_paid=1.5e9, dividend_per_share=2.0,
    )
    base.update(overrides)
    return base


def _cfg(tickers):
    return {
        "peers": tickers,
        "value_weights": {
            "ev_ebitda": 1.0, "p_fcf": 1.0, "fcf_yield": 1.0, "div_yield": 1.0,
        },
        "credit_weights": {"net_debt_ebitda": 1.0, "coverage": 1.0},
        "cache_ttl_hours": 24,
    }


def test_pipeline_ranks_cheap_name_highest():
    panel = [
        # CHEAP: bigger EBITDA, higher FCF, less debt => should rank Cheap
        _row("CHEAP", ebitda=10e9, operating_cash_flow=8e9, total_debt=10e9),
        _row("FAIR"),
        # RICH: smaller EBITDA, lower FCF, more debt => should rank Rich
        _row("RICH", ebitda=3e9, operating_cash_flow=2e9, total_debt=30e9),
    ]
    df = run(_cfg(["CHEAP", "FAIR", "RICH"]), provider=MockProvider(panel))

    assert set(df.index) == {"CHEAP", "FAIR", "RICH"}
    assert df["value_z"].idxmax() == "CHEAP"
    assert df["value_z"].idxmin() == "RICH"
    assert df.loc["CHEAP", "bucket"] == "Cheap"
    assert df.loc["RICH", "bucket"] == "Rich"
    # Credit z should also discriminate (CHEAP has lower leverage).
    assert df.loc["CHEAP", "credit_z"] > df.loc["RICH", "credit_z"]


def test_pipeline_attaches_zscore_columns():
    df = run(_cfg(["A", "B", "C"]), provider=MockProvider([
        _row("A", ebitda=5e9), _row("B"), _row("C", ebitda=7e9),
    ]))
    assert {"z_ev_ebitda", "z_fcf_yield", "z_net_debt_ebitda", "z_coverage"}.issubset(df.columns)
