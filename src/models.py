"""
Step 4 - one baseline and three model families behind a single interface:

    model.forecast(daily, origin) -> np.ndarray of 14 log-price forecasts for
                                     origin+1 ... origin+14 (calendar days)

Each call trains ONLY on information available at `origin`, so the same
objects plug straight into the rolling-origin backtest.

  Naive        tomorrow = today. Onion prices are close to a random walk, so this
               is the bar every model must clear.
  SARIMAX      classical statistics. ARIMA on log price + Fourier terms for the
               yearly cycle (a seasonal ARIMA with s=365 is impractical on daily
               data; Fourier terms capture the same shape with 2K parameters).
               The Kalman filter treats long gaps as missing, no imputation needed.
  Prophet      trend + seasonality decomposition; industry standard, robust to gaps.
  XGBoost      gradient boosting, direct strategy (one model per horizon), on the
               engineered features; predicts the h-day log change.
"""
from __future__ import annotations

import logging
import warnings

import numpy as np
import pandas as pd

from . import config as C
from .features import feature_columns

H = C.HORIZON


def _future_dates(origin: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(origin + pd.Timedelta(days=1), periods=H, freq="D")


class Naive:
    name = "Naive"

    def forecast(self, daily: pd.DataFrame, origin: pd.Timestamp) -> np.ndarray:
        return np.repeat(daily.loc[:origin, "y"].dropna().iloc[-1], H)


class SeasonalNaive:
    """Price on the same day last year (52 weeks earlier), shifted to today's level is
    NOT applied on purpose: this shows how little a pure calendar repeat explains."""
    name = "Seasonal naive"

    def forecast(self, daily, origin):
        past = daily["y"].reindex(_future_dates(origin) - pd.Timedelta(days=364))
        return past.ffill().bfill().fillna(daily.loc[:origin, "y"].dropna().iloc[-1]).values


# --------------------------------------------------------------------------- #
def fourier(dates: pd.DatetimeIndex, K: int = 3) -> pd.DataFrame:
    t = (dates - pd.Timestamp("2000-01-01")).days.values
    cols = {}
    for k in range(1, K + 1):
        cols[f"sin{k}"] = np.sin(2 * np.pi * k * t / 365.25)
        cols[f"cos{k}"] = np.cos(2 * np.pi * k * t / 365.25)
    return pd.DataFrame(cols, index=dates)


class Sarimax:
    name = "SARIMAX"
    GRID = [(1, 1, 0), (0, 1, 1), (1, 1, 1), (2, 1, 1), (2, 1, 2)]

    def __init__(self, order=None, K: int = 3):
        self.order, self.K, self._start = order, K, None

    def _series(self, daily, origin):
        return daily.loc[C.START_DATE:origin, "y"]

    def select_order(self, daily, upto) -> pd.DataFrame:
        """Pick (p,d,q) by AIC using data BEFORE the first backtest origin only."""
        from statsmodels.tsa.statespace.sarimax import SARIMAX
        y = self._series(daily, upto)
        rows = []
        for order in self.GRID:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                res = SARIMAX(y, exog=fourier(y.index, self.K), order=order, trend="n").fit(disp=False)
            rows.append({"order": order, "aic": res.aic})
        table = pd.DataFrame(rows).sort_values("aic").reset_index(drop=True)
        self.order = tuple(table.loc[0, "order"])
        return table

    def forecast(self, daily, origin):
        from statsmodels.tsa.statespace.sarimax import SARIMAX
        y = self._series(daily, origin)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = SARIMAX(y, exog=fourier(y.index, self.K), order=self.order, trend="n").fit(
                disp=False, start_params=self._start, maxiter=200)
        self._start = res.params.values       # warm start the next fold (speed only)
        return np.asarray(res.forecast(H, exog=fourier(_future_dates(origin), self.K)))


# --------------------------------------------------------------------------- #
class ProphetModel:
    name = "Prophet"

    def __init__(self, changepoint_prior_scale: float = 0.05):
        self.cps = changepoint_prior_scale
        for lg in ("cmdstanpy", "prophet"):
            logging.getLogger(lg).setLevel(logging.ERROR)

    def forecast(self, daily, origin):
        from prophet import Prophet
        logging.getLogger("cmdstanpy").setLevel(logging.ERROR)
        d = daily.loc[C.START_DATE:origin]
        d = d[d["is_observed"]]                     # real trading days only
        m = Prophet(yearly_seasonality=10, weekly_seasonality=False, daily_seasonality=False,
                    changepoint_prior_scale=self.cps, uncertainty_samples=0)
        m.fit(pd.DataFrame({"ds": d.index, "y": d["y"].values}))
        return m.predict(pd.DataFrame({"ds": _future_dates(origin)}))["yhat"].values


# --------------------------------------------------------------------------- #
XGB_PARAMS = dict(n_estimators=400, learning_rate=0.03, max_depth=4, min_child_weight=10,
                  subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
                  objective="reg:squarederror", tree_method="hist", n_jobs=1,
                  random_state=C.SEED)
# Two loss functions are compared on the DEVELOPMENT year only (never on the test year):
#   squared error  - the default; chases the mean, so a few crisis weeks dominate training
#   absolute error - matches the MAE we are judged on; chases the median, robust to shocks
XGB_LOSSES = {"L2 (squared)": "reg:squarederror", "L1 (absolute)": "reg:absoluteerror"}


def make_xgb(**overrides):
    from xgboost import XGBRegressor
    return XGBRegressor(**{**XGB_PARAMS, **overrides})


class XGBDirect:
    """One XGBoost model per horizon. `sup` = {h: supervised frame} built once
    (features are causal, so building them on the full history is safe; what
    must be filtered per fold is which TARGETS were already known)."""

    def __init__(self, sup: dict[int, pd.DataFrame], objective: str = "reg:squarederror",
                 name: str = "XGBoost"):
        self.sup, self.objective, self.name = sup, objective, name
        self.cols = feature_columns(sup[1])
        self.models: dict[int, object] = {}

    def _fit_one(self, h, origin):
        df = self.sup[h]
        # Training rows must have their TARGET date <= origin: on the forecast day
        # the outcome of the last h origins is not yet known. Using them would leak.
        tr = df[(df.index >= C.START_DATE) & df["target_ok"] & (df["target_date"] <= origin)]
        return h, make_xgb(objective=self.objective).fit(tr[self.cols], tr["target"])

    def fit(self, origin):
        from joblib import Parallel, delayed
        # the 14 horizon models are independent -> train them in parallel threads
        fitted = Parallel(n_jobs=-1, prefer="threads")(
            delayed(self._fit_one)(h, origin) for h in self.sup)
        self.models = dict(fitted)
        return self

    def forecast(self, daily, origin):
        self.fit(origin)
        y0 = daily.loc[origin, "y"]
        return np.array([y0 + self.models[h].predict(self.sup[h].loc[[origin], self.cols])[0]
                         for h in range(1, H + 1)])
