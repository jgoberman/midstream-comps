"""Streamlit dashboard for the midstream comps tool.

Run from the repo root:
    streamlit run app/dashboard.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from src.pipeline import run, load_config, DEFAULT_CACHE


st.set_page_config(page_title="Midstream Comps", layout="wide")
st.title("Midstream Comps & Relative Value")
st.caption(
    "Pulls fundamentals for a configurable peer set, computes valuation & "
    "credit metrics, and ranks each name on a peer-relative z-score composite."
)

cfg = load_config()

with st.sidebar:
    st.header("Peer set")
    edited = st.text_area(
        "Tickers (one per line)",
        value="\n".join(cfg["peers"]),
        height=240,
    )
    tickers = [t.strip().upper() for t in edited.splitlines() if t.strip()]

    st.header("Value-composite weights")
    value_weights = {
        k: st.slider(k, 0.0, 2.0, float(v), 0.1)
        for k, v in cfg["value_weights"].items()
    }
    credit_weights = cfg["credit_weights"]

    if st.button("Clear cache & re-pull"):
        for p in Path(DEFAULT_CACHE).glob("*.parquet"):
            p.unlink()
        st.success("Cache cleared.")

runtime_cfg = {
    "peers": tickers,
    "value_weights": value_weights,
    "credit_weights": credit_weights,
    "cache_ttl_hours": cfg.get("cache_ttl_hours", 24),
}

with st.spinner("Pulling & scoring..."):
    df = run(runtime_cfg)

display_cols = [
    c for c in [
        "price", "market_cap", "ev_ebitda", "p_fcf", "fcf_yield",
        "div_yield", "net_debt_ebitda", "coverage",
        "value_z", "credit_z", "bucket",
    ]
    if c in df.columns
]

st.subheader("Comp table")
st.dataframe(
    df[display_cols]
        .sort_values("value_z", ascending=False)
        .style.format({
            "price": "${:.2f}",
            "market_cap": "${:,.0f}",
            "ev_ebitda": "{:.1f}x",
            "p_fcf": "{:.1f}x",
            "fcf_yield": "{:.1%}",
            "div_yield": "{:.1%}",
            "net_debt_ebitda": "{:.2f}x",
            "coverage": "{:.2f}x",
            "value_z": "{:+.2f}",
            "credit_z": "{:+.2f}",
        }, na_rep="—"),
    use_container_width=True,
    height=420,
)

col1, col2 = st.columns(2)

with col1:
    st.subheader("EV/EBITDA vs Net Debt/EBITDA")
    scatter_df = (
        df[["ev_ebitda", "net_debt_ebitda", "bucket"]]
        .dropna()
        .reset_index()
    )
    if not scatter_df.empty:
        st.scatter_chart(
            scatter_df,
            x="net_debt_ebitda",
            y="ev_ebitda",
            color="bucket",
        )
        st.caption(
            "Bottom-left = cheap-and-clean. Top-right = expensive-and-levered. "
            "Hover for ticker."
        )
    else:
        st.info("Not enough data to draw the scatter.")

with col2:
    st.subheader("Value z-score by ticker")
    bar_df = df[["value_z"]].dropna().sort_values("value_z", ascending=False)
    if not bar_df.empty:
        st.bar_chart(bar_df)

with st.expander("Methodology"):
    st.markdown(
        """
- Every raw metric is converted to a peer-group z-score: `z = (x − μ) / σ`.
- Direction is normalized: positive z always means **more attractive**
  (cheaper for value metrics, safer for credit metrics).
- **Value z** = weighted mean of EV/EBITDA, P/FCF, FCF yield, and dividend
  yield z-scores. Weights are editable in the sidebar.
- **Credit z** = mean of net debt/EBITDA and coverage z-scores. Kept as its
  own column so you can ask *"is this cheap because it's levered?"*
- Tercile bucketing on the Value composite gives the Cheap/Fair/Rich tag.
- Per-row weights are renormalized over the non-NaN entries, so a single
  missing field on one ticker doesn't kill its composite.
- Data: yfinance (free, occasionally noisy). EBITDA is read directly from
  `info.ebitda`; FCF = TTM operating cash flow − capex from the latest
  annual `cashflow` statement.
        """
    )
