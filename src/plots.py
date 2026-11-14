"""All figures. One visual system: validated colour-blind-safe palette, thin
marks, recessive grid, legends for >= 2 series, ink-coloured text."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config as C

K = C.COLORS
MODEL_COLORS = {"Naive": K["muted"], "Seasonal naive": "#b9b8b2", "SARIMAX": K["s1"],
                "Prophet": K["s2"], "XGBoost": K["s3"], "Ensemble (weighted)": K["s7"],
                "Ensemble (equal)": K["s5"]}

plt.rcParams.update({
    "figure.facecolor": K["surface"], "axes.facecolor": K["surface"],
    "savefig.facecolor": K["surface"], "figure.dpi": 110, "savefig.dpi": 160,
    "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.labelcolor": K["ink2"], "axes.edgecolor": K["grid"], "text.color": K["ink"],
    "xtick.color": K["ink2"], "ytick.color": K["ink2"], "axes.grid": True,
    "grid.color": K["grid"], "grid.linewidth": 0.7, "axes.spines.top": False,
    "axes.spines.right": False, "lines.linewidth": 1.6, "legend.frameon": False,
    "legend.fontsize": 9,
})


def _save(fig, name):
    C.FIG_DIR.mkdir(parents=True, exist_ok=True)
    path = C.FIG_DIR / name
    fig.savefig(path, bbox_inches="tight")
    return path


def _rupees(ax):
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"₹{v:,.0f}"))


# --------------------------------------------------------------------------- #
def raw_series(daily: pd.DataFrame, blackout: tuple | None = None):
    w = daily[daily.index >= C.START_DATE]
    obs = w[w["is_observed"] | w["corrected"]]
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.plot(w.index, w["modal"], color=K["s1"], lw=1.2, label="Modal price (cleaned, daily)")
    bad = w[w["corrected"]]
    ax.scatter(bad.index, bad["modal_raw"], marker="x", s=40, color=K["critical"], zorder=5,
               label=f"Entry errors treated as missing ({len(bad)})")
    kept = obs[obs["flag_spike"] & ~obs["corrected"]]
    ax.scatter(kept.index, kept["modal_raw"], s=22, facecolor="none", edgecolor=K["s4"], lw=1.3,
               zorder=4, label=f"Flagged jumps kept as real shocks ({len(kept)})")
    if blackout:
        ax.axvspan(*blackout, color=K["grid"], alpha=0.7, lw=0)
        mid = blackout[0] + (blackout[1] - blackout[0]) / 2
        ax.text(mid, ax.get_ylim()[1] * 0.93, "No data published\n(Agmarknet 2.0 migration)",
                ha="center", va="top", fontsize=8.5, color=K["ink2"])
    ymax = np.nanmax(w["modal"])
    for d, lab in C.POLICY_EVENTS.items():
        d = pd.Timestamp(d)
        ax.axvline(d, color=K["ink2"], lw=0.8, ls=":")
        ax.text(d, ymax * 1.02, lab, rotation=90, fontsize=7.5, color=K["ink2"], ha="right", va="top")
    _rupees(ax)
    ax.set_ylabel("₹ per quintal")
    ax.set_title("Lasalgaon onion modal price, 2019–2026")
    ax.legend(loc="upper left", ncol=3, bbox_to_anchor=(0, -0.08))
    return fig, _save(fig, "fig01_price_history.png")


def gap_profile(audit: dict):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.4))
    g = audit["gaps_summary"]
    axes[0].barh(g["kind"].astype(str), g["missing_days"], color=K["s1"], height=0.6)
    for i, (n, m) in enumerate(zip(g["n_gaps"], g["missing_days"])):
        axes[0].text(m, i, f"  {m:,} days in {n} gap{'' if n == 1 else 's'}", va="center", fontsize=8.5, color=K["ink2"])
    axes[0].set_title("Missing calendar days by gap length")
    axes[0].invert_yaxis(); axes[0].set_xlabel("missing days"); axes[0].grid(axis="y", visible=False)
    axes[0].set_xlim(0, g["missing_days"].max() * 1.6)
    dow = audit["missing_by_weekday"]["missing_days"].reindex(
        ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]).fillna(0)
    axes[1].bar([d[:3] for d in dow.index], dow.values, color=K["s1"], width=0.6)
    axes[1].set_title("…and by weekday (Sunday = weekly closure)")
    axes[1].grid(axis="x", visible=False)
    fig.tight_layout()
    return fig, _save(fig, "fig02_missing_days.png")


def horizon_curves(byh: pd.DataFrame, order: list[str]):
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    for m in order:
        if m not in byh:
            continue
        ls = "--" if m in ("Naive", "Seasonal naive") else "-"
        ax.plot(byh.index, byh[m], ls=ls, color=MODEL_COLORS[m], marker="o", ms=4, label=m)
    _rupees(ax)
    ax.set_xticks(range(1, 15))
    ax.set_xlim(0.5, 14.5)
    ax.set_xlabel("days ahead (h)"); ax.set_ylabel("mean absolute error, ₹/qtl")
    ax.set_title("Forecast error grows with the horizon (test year, rolling-origin backtest)")
    ax.legend(loc="upper left")
    return fig, _save(fig, "fig03_error_by_horizon.png")


def backtest_paths(daily, bt, model: str, start, end):
    fig, ax = plt.subplots(figsize=(12, 4.2))
    a = daily.loc[start:end]
    ax.plot(a.index, a["modal"], color=K["ink"], lw=1.3, label="Actual modal price")
    for i, (o, g) in enumerate(bt[bt["model"] == model].groupby("origin")):
        ax.plot(g["date"], g["pred"], color=MODEL_COLORS[model], lw=1.6,
                label=f"{model}: 14-day forecasts from each origin" if i == 0 else None)
        ax.plot([o], [daily.loc[o, "modal"]], "o", ms=3, color=MODEL_COLORS[model])
    _rupees(ax); ax.set_ylabel("₹ per quintal")
    ax.set_title(f"What the backtest looks like: {model}, a fresh forecast every 14 days")
    ax.legend(loc="upper left")
    return fig, _save(fig, "fig04_backtest_paths.png")


def final_forecast(daily, fc: dict, rq: pd.DataFrame, origin, best: str,
                   future: dict | None = None, history_start=None):
    """fc = {model: 14 log-preds from `origin`}; future = {model: 14 log-preds from last date}."""
    hist_start = history_start or origin - pd.Timedelta(days=90)
    dates = pd.date_range(origin + pd.Timedelta(days=1), periods=C.HORIZON)
    fig, ax = plt.subplots(figsize=(12, 4.8))
    a = daily.loc[hist_start:dates[-1]]
    obs = a[a["is_observed"]]
    ax.plot(a.index, a["modal"], color=K["ink"], lw=1.3, label="Actual modal price")
    ax.plot(obs.index, obs["modal"], "o", ms=2.5, color=K["ink"])
    ax.axvspan(dates[0] - pd.Timedelta(hours=12), dates[-1] + pd.Timedelta(hours=12),
               color=K["grid"], alpha=0.45, lw=0)
    for m, p in fc.items():
        if m == best:
            continue
        ax.plot(dates, np.exp(p), color=MODEL_COLORS[m], lw=1.1, alpha=0.75, label=m)
    q = rq.loc[best]
    p = fc[best]
    ax.fill_between(dates, np.exp(p + q["q_lo"].values), np.exp(p + q["q_hi"].values),
                    color=MODEL_COLORS[best], alpha=0.18, lw=0,
                    label=f"{best}: {int(C.INTERVAL * 100)}% interval (from backtest errors)")
    ax.plot(dates, np.exp(p), color=MODEL_COLORS[best], lw=2.4, label=f"{best} (selected model)")
    if future:
        fd = pd.date_range(daily.index[-1] + pd.Timedelta(days=1), periods=C.HORIZON)
        pf = future[best]
        ax.fill_between(fd, np.exp(pf + q["q_lo"].values), np.exp(pf + q["q_hi"].values),
                        color=MODEL_COLORS[best], alpha=0.10, lw=0)
        ax.plot(fd, np.exp(pf), color=MODEL_COLORS[best], lw=2, ls="--",
                label=f"{best}: next 14 days (no actuals yet)")
    ax.axvline(origin, color=K["ink2"], lw=0.8, ls=":")
    ax.text(origin, ax.get_ylim()[1], " forecast made here", fontsize=8, color=K["ink2"], va="top")
    _rupees(ax); ax.set_ylabel("₹ per quintal")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%Y"))
    ax.set_title("Two-week forecast vs the most recent actuals — Lasalgaon onion")
    ax.legend(loc="upper left", fontsize=8.5, ncol=2)
    return fig, _save(fig, "fig05_forecast_vs_actuals.png")


def validation_gap(table: pd.DataFrame):
    """table: index = setup, column MAE (₹)."""
    t = table.sort_values("MAE")
    colors = [K["s2"] if "Random 80/20" in s else K["s1"] for s in t.index]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.barh(t.index, t["MAE"], color=colors, height=0.55)
    for i, v in enumerate(t["MAE"]):
        ax.text(v, i, f"  ₹{v:,.0f}", va="center", fontsize=9, color=K["ink"])
    ax.invert_yaxis(); ax.grid(axis="y", visible=False)
    ax.set_xlim(0, t["MAE"].max() * 1.18)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"₹{v:,.0f}"))
    ax.set_xlabel("MAE, ₹/qtl (XGBoost, all 14 horizons pooled)")
    ax.set_title("Same model, different validation: shuffling flatters the error")
    return fig, _save(fig, "fig06_random_vs_time_split.png")


def importance(models: dict, cols: list[str], hs=(1, 14), top: int = 12):
    fig, axes = plt.subplots(1, len(hs), figsize=(11, 4.2))
    for ax, h in zip(axes, hs):
        imp = pd.Series(models[h].get_booster().get_score(importance_type="gain"))
        imp = (imp / imp.sum()).sort_values(ascending=True).tail(top)
        ax.barh(imp.index, imp.values, color=K["s3"], height=0.6)
        ax.set_title(f"XGBoost h={h}: share of total gain")
        ax.grid(axis="y", visible=False)
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    fig.tight_layout()
    return fig, _save(fig, "fig07_feature_importance.png")
