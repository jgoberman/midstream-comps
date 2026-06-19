# Midstream Comps & Relative-Value Dashboard

Automated peer-comparison tool for North American midstream operators. Pulls
fundamentals, computes valuation and credit metrics, and ranks each name on a
peer-relative z-score composite so you can see which peers screen cheap or
rich versus the group.

Originally built to extend a Targa Resources (TRGP) stock pitch — instead of
re-running the comp work by hand every quarter, this tool reproduces it on
demand against any configurable peer set.

## Quick start

```bash
pip install -r requirements.txt
pytest                                  # 21 unit tests, no network needed
streamlit run app/dashboard.py          # launch the dashboard
```

As a library:

```python
from src.pipeline import run
df = run()
df.sort_values("value_z", ascending=False)
```

The exploratory notebook is at [notebooks/01_walkthrough.ipynb](notebooks/01_walkthrough.ipynb).

## Peer set

Default peers — edit `config/peers.yaml`:

`TRGP, ENB, ET, WMB, OKE, KMI, MPLX, PAA, LNG, EPD`

Mixed by design — C-corps (TRGP, ENB, WMB, OKE, KMI, LNG) and MLPs (ET, MPLX,
PAA, EPD). The tool treats cash distributions and dividends the same way;
both flow through the "dividends paid" line on the cash flow statement.

## Metrics

| Metric             | Formula                                  | Direction               |
|--------------------|------------------------------------------|-------------------------|
| EV/EBITDA          | (Mkt Cap + Total Debt − Cash) / EBITDA   | lower = cheaper         |
| P/FCF              | Mkt Cap / FCF                            | lower = cheaper         |
| FCF yield          | FCF / Mkt Cap                            | higher = cheaper        |
| Dividend yield     | TTM div per share / Price                | higher = more income    |
| Net debt / EBITDA  | (Total Debt − Cash) / EBITDA             | lower = stronger credit |
| Coverage           | FCF / Dividends paid                     | higher = safer payout   |

FCF = Operating Cash Flow − CapEx (both stored as positive magnitudes
internally — see [src/data/base.py](src/data/base.py)). EBITDA is pulled
directly from `yfinance.info`; when missing, the row gets NaN and the
ticker is logged.

## Scoring methodology

1. For each metric, compute a peer-group z-score: `z = (x − μ) / σ`.
2. Flip signs on "lower-is-cheaper" metrics so **positive z always means
   more attractive** (cheaper for value metrics, safer for credit metrics).
3. Two sub-composites, weights configurable in `config/peers.yaml`:
   - **Value z** = weighted mean of EV/EBITDA, P/FCF, FCF yield, and
     dividend yield z-scores.
   - **Credit z** = weighted mean of net debt/EBITDA and coverage z-scores.
4. Headline rank uses Value z. Credit z stays as its own column so you can
   ask "is this cheap because it's levered?" without conflating signals.
5. Tercile bucketing on Value z → **Cheap / Fair / Rich**.

Per-row weights are renormalized over the non-NaN entries, so a missing
field on a single ticker doesn't kill its composite.

Equal weights are the v1 default — symmetric across the four value metrics
and easy to defend in a writeup. Adjust via `value_weights` in the config or
the sliders in the dashboard sidebar.

## Data layer

The data pull lives behind a `DataProvider` interface
([src/data/base.py](src/data/base.py)) with one concrete implementation:
[YFinanceProvider](src/data/yfinance_provider.py). Adding a Financial
Modeling Prep or EIA provider means writing one new class — no metric or
scoring code changes.

A [CachedProvider](src/data/cache.py) wraps any underlying provider with a
per-ticker parquet cache (TTL default 24h) stored under `data/cache/` (which
is git-ignored). First run hits yfinance for every name; every subsequent
run within the TTL is instant.

## Data caveats

- **yfinance is best-effort.** Field availability varies by ticker and by
  yfinance version. Missing fields are logged per ticker (stderr).
- **EBITDA from `info`** is whatever yfinance reports — usually TTM, but
  the exact basis depends on the underlying source. Honest enough for a
  portfolio piece; swap to a paid provider for production work.
- **MLP nuance.** Distribution coverage uses cash distributions to all
  unit holders. Common-unit-only coverage would require partitioning the
  "dividends paid" line, which yfinance doesn't expose — out of scope for v1.
- **Point-in-time only.** v1 ranks the current snapshot. A historical mode
  (last N quarters of z-scores) is the obvious next extension.

## Repo layout

```
midstream_comps/
├── config/peers.yaml         # peer list + weights (edit me)
├── src/
│   ├── data/                 # DataProvider interface + yfinance impl + cache
│   ├── metrics/              # valuation + credit metric functions
│   ├── scoring/              # z-scores, composite, bucketing
│   └── pipeline.py           # end-to-end orchestrator
├── notebooks/01_walkthrough.ipynb
├── tests/                    # pytest unit tests (no network)
├── app/dashboard.py          # Streamlit app
└── data/cache/               # parquet cache (gitignored)
```

## Tests

```bash
pytest -v
```

21 unit tests cover the metric functions, the scoring math (z-score
sign-flipping, NaN renormalization, tercile bucketing), and an end-to-end
pipeline run via a mock provider. No network or yfinance install required.
