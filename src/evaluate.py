"""
Step 5 - evaluation.

A. Rolling-origin backtest (respects time): 26 origins, every 14 days, over the
   last 52 weeks of the continuous series. At each origin every model trains on
   the past only and forecasts the next 14 days. Scored on real trading days only.
B. Random 80/20 split of the XGBoost training rows (shuffled), same model,
   same features - the setup the task asks us to contrast.
   Plus two controls that isolate *why* B looks better:
   - chronological 80/20 (same rows, same 80/20 ratio, no shuffling)
   - blocked random split with a 30-day embargo (random, but no near-neighbours)
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from . import config as C
from .features import feature_columns
from .models import H, make_xgb


# --------------------------------------------------------------------------- #
def metrics(actual: np.ndarray, pred: np.ndarray) -> dict:
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    err = pred - actual
    return {"MAE": np.mean(np.abs(err)),
            "RMSE": np.sqrt(np.mean(err ** 2)),
            "MAPE_%": 100 * np.mean(np.abs(err) / actual),
            "n": len(actual)}


def origins_before(end: pd.Timestamp, n: int, step: int = C.BACKTEST_STEP) -> list[pd.Timestamp]:
    """n origins spaced `step` days apart, the last one ending exactly at `end`."""
    return sorted(end - pd.Timedelta(days=H) - pd.Timedelta(days=step * k) for k in range(n))


def backtest(models: list, daily: pd.DataFrame, origins: list[pd.Timestamp],
             verbose: bool = True) -> pd.DataFrame:
    rows = []
    for m in models:
        t0 = time.time()
        for o in origins:
            pred = m.forecast(daily, o)
            dates = pd.date_range(o + pd.Timedelta(days=1), periods=H)
            rows.append(pd.DataFrame({
                "model": m.name, "origin": o, "h": np.arange(1, H + 1), "date": dates,
                "pred_log": pred,
                "actual_log": daily["y"].reindex(dates).values,
                "observed": daily["is_observed"].reindex(dates).fillna(False).values,
            }))
        if verbose:
            print(f"  {m.name:<15} {len(origins)} folds in {time.time() - t0:5.1f}s", flush=True)
    bt = pd.concat(rows, ignore_index=True)
    bt["pred"] = np.exp(bt["pred_log"])
    bt["actual"] = np.exp(bt["actual_log"])
    return bt


def add_ensemble(bt: pd.DataFrame, members, name: str, weights: dict | None = None) -> pd.DataFrame:
    """Weighted average of member forecasts in log space. Weights must be fixed
    BEFORE the period being scored (equal, or learned on the development year);
    tuning them on the test folds would be selection on the test set."""
    w = weights or {m: 1 / len(members) for m in members}
    sub = bt[bt["model"].isin(members)].copy()
    sub["w"] = sub["model"].map(w)
    sub["wp"] = sub["w"] * sub["pred_log"]
    e = (sub.groupby(["origin", "h", "date"], as_index=False)
         .agg(wp=("wp", "sum"), wsum=("w", "sum"), actual_log=("actual_log", "first"),
              observed=("observed", "first")))
    e["pred_log"] = e["wp"] / e["wsum"]
    e["model"] = name
    e["pred"], e["actual"] = np.exp(e["pred_log"]), np.exp(e["actual_log"])
    return pd.concat([bt, e[bt.columns]], ignore_index=True)


def inverse_mae_weights(bt: pd.DataFrame, members) -> dict:
    """Forecast-combination weights proportional to 1/MAE (Bates & Granger 1969
    use 1/MSE; 1/MAE matches our metric and is less swayed by single shocks)."""
    s = bt[bt["observed"] & bt["model"].isin(members)]
    mae = s.assign(ae=(s["pred"] - s["actual"]).abs()).groupby("model")["ae"].mean()
    inv = 1 / mae
    return (inv / inv.sum()).to_dict()


def win_rate(bt: pd.DataFrame, model: str, ref: str = "Naive") -> float:
    """Share of forecast origins where `model` has a lower 14-day MAE than `ref`."""
    s = bt[bt["observed"]].assign(ae=lambda d: (d["pred"] - d["actual"]).abs())
    per = s.pivot_table(index="origin", columns="model", values="ae", aggfunc="mean")
    return float((per[model] < per[ref]).mean())


def summarize(bt: pd.DataFrame) -> pd.DataFrame:
    s = bt[bt["observed"]]
    out = s.groupby("model").apply(lambda g: pd.Series(metrics(g["actual"], g["pred"])),
                                   include_groups=False)
    naive = out.loc["Naive", "MAE"]
    out["skill_vs_naive_%"] = 100 * (1 - out["MAE"] / naive)
    return out.sort_values("MAE")


def by_horizon(bt: pd.DataFrame) -> pd.DataFrame:
    s = bt[bt["observed"]].copy()
    s["abs_err"] = (s["pred"] - s["actual"]).abs()
    return s.pivot_table(index="h", columns="model", values="abs_err", aggfunc="mean")


def residual_quantiles(bt: pd.DataFrame, level: float = C.INTERVAL) -> pd.DataFrame:
    """Empirical prediction-interval offsets per model and horizon, in log space,
    taken from backtest errors (honest: it is how wrong we actually were)."""
    s = bt[bt["observed"]].copy()
    s["res"] = s["actual_log"] - s["pred_log"]
    lo, hi = (1 - level) / 2, 1 - (1 - level) / 2
    q = s.groupby(["model", "h"])["res"].quantile([lo, hi]).unstack().rename(
        columns={lo: "q_lo", hi: "q_hi"})
    # Origins are 14 days apart, so some horizons always land on a Sunday (never scored).
    # Fill those horizons by interpolating between neighbours: uncertainty grows smoothly in h.
    full = pd.MultiIndex.from_product([q.index.levels[0], range(1, H + 1)], names=["model", "h"])
    return (q.reindex(full).groupby(level="model", group_keys=False)
            .apply(lambda g: g.interpolate(limit_direction="both")))


def coverage(bt: pd.DataFrame, rq: pd.DataFrame) -> pd.Series:
    s = bt[bt["observed"]].join(rq, on=["model", "h"])
    inside = (s["actual_log"] >= s["pred_log"] + s["q_lo"]) & (s["actual_log"] <= s["pred_log"] + s["q_hi"])
    return inside.groupby(s["model"]).mean()


# --------------------------------------------------------------------------- #
# Random vs time-ordered validation on the SAME XGBoost model
# --------------------------------------------------------------------------- #
def _score_split(sup: dict, split_fn, label: str, objective: str) -> dict:
    """Fit the same XGBoost config per horizon on the train rows, score in Rs on test rows.
    `split_fn(d, h)` returns (train_mask, test_mask); rows in neither are unused."""
    errs_abs, errs_pct, errs_sq = [], [], []
    for h, df in sup.items():
        d = df[(df.index >= C.START_DATE) & df["target_ok"]]
        cols = feature_columns(d)
        tr_mask, te_mask = split_fn(d, h)
        tr, te = d[tr_mask], d[te_mask]
        m = make_xgb(objective=objective, n_jobs=-1).fit(tr[cols], tr["target"])
        lvl = te["lag_0"].values                         # log price at origin
        pred = np.exp(lvl + m.predict(te[cols]))
        act = np.exp(lvl + te["target"].values)
        errs_abs.append(np.abs(pred - act)); errs_pct.append(np.abs(pred - act) / act)
        errs_sq.append((pred - act) ** 2)
    a = np.concatenate(errs_abs)
    return {"setup": label, "MAE": a.mean(), "RMSE": np.sqrt(np.concatenate(errs_sq).mean()),
            "MAPE_%": 100 * np.concatenate(errs_pct).mean(), "n_test": len(a)}


def random_split(d, h):
    """Task's random 80/20: shuffle rows, ignore time."""
    rng = np.random.default_rng(C.SEED + h)
    tr = rng.random(len(d)) < 0.8
    return tr, ~tr


def chrono_split(d, h):
    """Same rows, same 80/20 ratio, but the test set is the most recent 20%.
    Training rows whose TARGET falls in the test period are dropped too."""
    cut = d.index[int(0.8 * len(d))]
    tr = (d.index < cut) & (d["target_date"] < cut).values
    return tr, np.asarray(d.index >= cut)


def blocked_embargo_split(d, h, block=28, embargo=30):
    """Random 80/20 over 4-week BLOCKS, then remove training rows whose origin or
    target date lies within `embargo` days of any test row. Still random, but the
    model can no longer see the test day's close neighbours."""
    rng = np.random.default_rng(C.SEED + 100 + h)
    blk = ((d.index - d.index.min()).days // block).values
    ublk = np.unique(blk)
    test = np.isin(blk, ublk[rng.random(len(ublk)) < 0.2])
    span = pd.date_range(d.index.min() - pd.Timedelta(days=embargo),
                         d["target_date"].max() + pd.Timedelta(days=embargo))
    is_test_day = pd.Series(0, index=span)
    is_test_day.loc[d.index[test]] = 1
    near = is_test_day.rolling(2 * embargo + 1, center=True, min_periods=1).max() > 0
    near_origin = near.reindex(d.index).values
    near_target = near.reindex(pd.DatetimeIndex(d["target_date"])).values
    return ~test & ~near_origin & ~near_target, test


def random_vs_time(sup: dict, objective: str = "reg:squarederror") -> pd.DataFrame:
    out = [_score_split(sup, random_split, "Random 80/20 (shuffled)", objective),
           _score_split(sup, blocked_embargo_split, "Random blocks + 30-day embargo", objective),
           _score_split(sup, chrono_split, "Chronological 80/20", objective)]
    return pd.DataFrame(out).set_index("setup")
