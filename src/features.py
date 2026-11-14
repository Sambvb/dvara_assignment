"""
Step 3 - feature engineering for a DIRECT multi-horizon forecast.

Setup: at a forecast origin t (end of a market day) we predict the modal price
on t+1 ... t+14. One model per horizon h. Every feature is computed from data
up to and including t; the only things known about t+h are calendar facts.

Why direct (one model per h) and not recursive (predict t+1, feed it back,
predict t+2, ...)? Recursive forecasts feed their own errors back in, so
errors compound over 14 steps; and a single model that uses "yesterday's price"
as a feature cannot be used for day 14 without either recursion or leakage.

Target = log(price[t+h]) - log(price[t])  (the h-day log return), NOT the
price level. Tree models cannot predict values outside the range they saw in
training; predicting the *change* from today's price lets the forecast follow
the price to any level (e.g. the record highs of a crisis).

Leakage audit (also enforced by tests_leakage.py):
  feature group         uses data from        verdict
  lags                  t, t-1, ..., t-28     safe (past only)
  rolling stats         window ending at t    safe (trailing; never center=True)
  momentum              t vs t-k              safe
  year-ago level        t-364                 safe
  min/max spread        day t                 safe (published with day t)
  imputation flags      day t                 safe
  calendar of t+h       deterministic         safe (calendar is known in advance)
  export-ban dummy      -                     REJECTED: a ban is not known in advance
  centered rolling mean -                     REJECTED: uses t+1 ... t+k
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

LAGS = [0, 1, 2, 3, 7, 14, 21, 28]
WINDOWS = [7, 14, 30]

# Maharashtra onion crop calendar (by month of the TARGET date):
#   0 = late-kharif harvest arrives (Jan-Mar)
#   1 = rabi / summer ("unhali") harvest, prices usually lowest (Apr-May)
#   2 = lean season: market runs on stored rabi onion, prices climb (Jun-Sep)
#   3 = kharif harvest window, often the most volatile months (Oct-Dec)
CROP_SEASON = {1: 0, 2: 0, 3: 0, 4: 1, 5: 1, 6: 2, 7: 2, 8: 2, 9: 2, 10: 3, 11: 3, 12: 3}


def origin_features(daily: pd.DataFrame) -> pd.DataFrame:
    """Features known at the END of each calendar day t (index = origin date)."""
    y = daily["y"]
    f = pd.DataFrame(index=daily.index)
    for k in LAGS:
        f[f"lag_{k}"] = y.shift(k)
    for w in WINDOWS:
        r = y.rolling(w, min_periods=max(3, w // 2))
        f[f"roll_mean_{w}"] = r.mean() - y          # level relative to today
        f[f"roll_std_{w}"] = r.std()
    f["roll_min_30"] = y.rolling(30, min_periods=15).min() - y
    f["roll_max_30"] = y.rolling(30, min_periods=15).max() - y
    for k in [7, 14, 30]:
        f[f"mom_{k}"] = y - y.shift(k)
    f["dev_from_365_mean"] = y - y.rolling(365, min_periods=180).mean()
    f["yoy_change"] = y - y.shift(364)                # 52 weeks: same weekday
    f["spread_t"] = np.log(daily["max"]) - np.log(daily["min"])
    f["spread_mean_7"] = f["spread_t"].rolling(7, min_periods=3).mean()
    f["vol_ratio_7_30"] = f["roll_std_7"] / (f["roll_std_30"] + 1e-6)
    f["is_imputed_t"] = daily["is_imputed"].astype(float)
    f["days_since_trade"] = daily["days_since_trade"]
    f["imputed_share_7"] = daily["is_imputed"].astype(float).rolling(7, min_periods=1).mean()
    return f


def target_calendar(dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Calendar facts about the date being forecast (known in advance)."""
    doy = dates.dayofyear.values
    return pd.DataFrame({
        "tgt_doy_sin": np.sin(2 * np.pi * doy / 365.25),
        "tgt_doy_cos": np.cos(2 * np.pi * doy / 365.25),
        "tgt_month": dates.month.values,
        "tgt_dow": dates.dayofweek.values,
        "tgt_crop_season": pd.Series(dates.month).map(CROP_SEASON).values,
    }, index=dates)


def supervised(daily: pd.DataFrame, h: int, feats: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    Rows = forecast origins t. Columns = features at t, calendar of t+h, and
    the target y[t+h] - y[t]. `target_ok` marks rows usable for training/scoring:
    today's price exists AND the target day is a REAL trading day (not imputed).
    """
    feats = origin_features(daily) if feats is None else feats
    X = feats.copy()
    tgt_dates = daily.index + pd.Timedelta(days=h)
    cal = target_calendar(tgt_dates)
    for c in cal.columns:
        X[c] = cal[c].values
    y_future = daily["y"].reindex(tgt_dates).values
    observed_future = daily["is_observed"].reindex(tgt_dates).fillna(False).values.astype(bool)
    X["target"] = y_future - daily["y"].values
    X["target_date"] = tgt_dates
    X["target_ok"] = daily["y"].notna().values & observed_future & np.isfinite(X["target"].values)
    return X





def feature_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in ("target", "target_date", "target_ok")]
