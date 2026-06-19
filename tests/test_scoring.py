import numpy as np
import pandas as pd

from src.scoring import relative


def test_zscore_lower_is_better_flips_sign():
    s = pd.Series([5, 10, 15], index=list("ABC"), dtype=float)
    z_high = relative.zscore(s, lower_is_better=False)
    z_low = relative.zscore(s, lower_is_better=True)
    # A has the lowest raw value — that's "cheaper" when lower_is_better=True,
    # so A should have the highest (positive) z.
    assert z_low["A"] > z_low["C"]
    assert z_high["A"] < z_high["C"]
    pd.testing.assert_series_equal(z_low, -z_high)


def test_zscore_zero_std_returns_zeros():
    s = pd.Series([7, 7, 7], index=list("ABC"), dtype=float)
    assert (relative.zscore(s, lower_is_better=False) == 0).all()


def test_zscore_skips_nan_in_mean_std():
    s = pd.Series([1.0, 2.0, np.nan, 4.0], index=list("ABCD"))
    z = relative.zscore(s, lower_is_better=False)
    assert pd.isna(z["C"])
    assert abs(z.drop("C").sum()) < 1e-9  # non-NaN z-scores sum to zero


def test_compute_zscores_aligns_signs():
    df = pd.DataFrame({
        "ev_ebitda": [8.0, 10.0, 12.0],   # lower-is-better
        "fcf_yield": [0.05, 0.07, 0.09],  # higher-is-better
    }, index=list("ABC"))
    z = relative.compute_zscores(df)
    assert z["ev_ebitda"]["A"] > z["ev_ebitda"]["C"]   # A is cheapest
    assert z["fcf_yield"]["C"] > z["fcf_yield"]["A"]   # C has highest yield


def test_weighted_mean_equal_weights_matches_row_mean():
    z = pd.DataFrame({
        "a": [1.0, -1.0, 0.5],
        "b": [-1.0, 1.0, -0.5],
    }, index=list("XYZ"))
    out = relative.weighted_mean(z, {"a": 1.0, "b": 1.0})
    pd.testing.assert_series_equal(out, z.mean(axis=1), check_names=False)


def test_weighted_mean_renormalizes_when_metric_is_nan():
    z = pd.DataFrame({"a": [1.0, np.nan], "b": [3.0, 3.0]}, index=list("XY"))
    out = relative.weighted_mean(z, {"a": 1.0, "b": 1.0})
    assert out["X"] == 2.0    # (1 + 3) / 2
    assert out["Y"] == 3.0    # only b is available


def test_bucket_assigns_cheap_to_top_tercile():
    z = pd.Series([2.0, 1.5, 1.0, 0.5, 0.0, -0.5, -1.0, -1.5, -2.0],
                  index=list("ABCDEFGHI"))
    b = relative.bucket(z)
    assert b[z.idxmax()] == "Cheap"
    assert b[z.idxmin()] == "Rich"


def test_bucket_handles_tiny_panel():
    out = relative.bucket(pd.Series([1.0, 0.5], index=["A", "B"]))
    assert (out == "—").all()
