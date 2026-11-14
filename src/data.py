"""
Step 1 (audit) and Step 2 (cleaning) for the Lasalgaon onion series.

Design rule for every cleaning step: it may only use information that was
available on that day (same-day or past values). That keeps cleaning
"causal", so the cleaned history the model trains on is the same history a
forecaster would have had in real time. `tests_leakage.py` checks this.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

PRICE_COLS = ["Min_Price", "Max_Price", "Modal_Price"]


# --------------------------------------------------------------------------- #
# Load
# --------------------------------------------------------------------------- #
def load_raw(path=C.RAW_FILE) -> pd.DataFrame:
    """Read the raw API dump with minimal typing only (no cleaning)."""
    df = pd.read_csv(path, dtype=str)
    df["date"] = pd.to_datetime(df["Arrival_Date"], format="%d/%m/%Y")
    for c in PRICE_COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["Market_raw"] = df["Market"]
    df["Market"] = df["Market"].str.strip()
    # The market was renamed in the Agmarknet 2.0 migration.
    df["era"] = np.where(df["Market"] == "Lasalgaon", "legacy", "agmarknet2")
    return df.sort_values(["date", "Variety", "Grade"]).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Step 1 - audit (describe, change nothing)
# --------------------------------------------------------------------------- #
def _runs(mask: pd.Series) -> pd.DataFrame:
    """Start/end/length of consecutive True runs in a boolean series."""
    grp = (mask != mask.shift()).cumsum()
    out = (mask[mask].groupby(grp[mask])
           .agg(start=lambda s: s.index.min(), end=lambda s: s.index.max(), length="size"))
    return out.reset_index(drop=True)


def audit(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return a dictionary of small tables describing what is odd in the raw data."""
    out: dict[str, pd.DataFrame] = {}
    d = df[df["date"] >= C.START_DATE]

    # 1. Overview per era
    out["overview"] = (d.groupby("era")
                       .agg(rows=("date", "size"), first=("date", "min"), last=("date", "max"),
                            trading_days=("date", "nunique"))
                       .reindex(["legacy", "agmarknet2"]))

    # 2. Variety / grade labels per era (the labels change at the migration)
    out["labels"] = d.groupby(["era", "Variety", "Grade"]).size().rename("rows").reset_index()

    # 3. Duplicates
    exact = d.duplicated(subset=["date", "Variety", "Grade"] + PRICE_COLS, keep=False)
    per_day = d.groupby("date").size()
    out["duplicates"] = pd.DataFrame({
        "exact_duplicate_rows": [int(d.duplicated(subset=["date", "Variety", "Grade"] + PRICE_COLS).sum())],
        "rows_in_exact_dup_groups": [int(exact.sum())],
        "days_with_>1_row": [int((per_day > 1).sum())],
        "max_rows_on_one_day": [int(per_day.max())],
        "same_day_same_variety_diff_price": [int(
            d.groupby(["date", "Variety", "Grade"])["Modal_Price"].nunique().gt(1).sum())],
    })

    # 4. Calendar gaps (missing days between first and last date)
    days = pd.Series(1, index=pd.DatetimeIndex(sorted(d["date"].unique())))
    cal = days.reindex(pd.date_range(days.index.min(), days.index.max(), freq="D")).isna()
    gaps = _runs(cal)
    gaps["kind"] = pd.cut(gaps["length"], [0, 1, 3, 7, 30, 10_000],
                          labels=["1 day", "2-3 days", "4-7 days", "8-30 days", ">30 days"])
    out["gaps_summary"] = gaps.groupby("kind", observed=False).agg(
        n_gaps=("length", "size"), missing_days=("length", "sum")).reset_index()
    out["gaps_longest"] = gaps.sort_values("length", ascending=False).head(8).reset_index(drop=True)
    missing_dow = pd.Series(cal[cal].index.day_name()).value_counts()
    out["missing_by_weekday"] = missing_dow.rename("missing_days").to_frame()

    # 5. Internal-consistency violations
    out["sanity"] = pd.DataFrame({
        "min_gt_max": [int((d["Min_Price"] > d["Max_Price"]).sum())],
        "modal_below_min": [int((d["Modal_Price"] < d["Min_Price"]).sum())],
        "modal_above_max": [int((d["Modal_Price"] > d["Max_Price"]).sum())],
        "zero_or_missing_modal": [int((d["Modal_Price"].fillna(0) <= 0).sum())],
        "missing_min_or_max": [int((d["Min_Price"].isna() | d["Max_Price"].isna()).sum())],
    })

    # 6. Variety mix: are the varieties the same product price-wise?
    piv = d.pivot_table(index="date", columns="Variety", values="Modal_Price", aggfunc="median")
    if {"Red", "Other"} <= set(piv.columns):
        both = piv[["Red", "Other"]].dropna()
        ratio = both["Red"] / both["Other"]
        out["variety_mix"] = pd.DataFrame({
            "days_with_Red_and_Other": [len(both)],
            "median_Red_over_Other": [round(ratio.median(), 2)],
            "p10_ratio": [round(ratio.quantile(.1), 2)], "p90_ratio": [round(ratio.quantile(.9), 2)],
            "days_differing_>20%": [int((np.abs(np.log(ratio)) > np.log(1.2)).sum())],
        })
    out["variety_by_month"] = pd.crosstab(d["era"] + ":" + d["Variety"], d["date"].dt.month)

    # 7. Biggest day-on-day jumps of the naive all-rows daily median (errors, shocks, or mix?)
    daily = d.groupby("date")["Modal_Price"].median()
    n_var = d.groupby("date")["Variety"].nunique()
    r = np.log(daily).diff()
    nxt = r.shift(-1)
    jumps = pd.DataFrame({"modal": daily, "log_change": r, "next_log_change": nxt}).dropna()
    jumps["pct_change"] = (np.exp(jumps["log_change"]) - 1) * 100
    jumps["reverts_next_day"] = (np.sign(jumps["log_change"]) != np.sign(jumps["next_log_change"])) & \
                                (jumps["next_log_change"].abs() > 0.6 * jumps["log_change"].abs())
    jumps["varieties_that_day"] = n_var.reindex(jumps.index)
    out["top_jumps"] = (jumps.reindex(jumps["log_change"].abs().sort_values(ascending=False).index)
                        .head(10)[["modal", "pct_change", "reverts_next_day", "varieties_that_day"]].round(1))

    # 8. Flat stretches: identical modal price on consecutive trading days
    same = daily.diff().eq(0)
    runs = _runs(same)
    runs["trading_days"] = runs["length"] + 1
    out["flat_runs"] = runs[runs["trading_days"] >= C.FLAT_RUN_MIN].reset_index(drop=True)
    return out


# --------------------------------------------------------------------------- #
# Step 2 - cleaning
# --------------------------------------------------------------------------- #
def clean(df: pd.DataFrame, end: str | None = None) -> pd.DataFrame:
    """
    Raw rows -> one row per calendar day, with flags that keep every decision visible.

    Decisions (and why not the obvious alternative):
      0) ONE variety: summer onion ("Other" legacy / "Unhali" Agmarknet 2.0). Not the
         median across varieties: Red and summer onion are different products whose
         prices differ by up to +-30%, so a cross-variety median jumps whenever the
         mix of rows changes (e.g. -42% on 2024-10-25 purely from two Red rows).
      a) Exact duplicate rows -> dropped. They carry no information.
      b) Several rows on one day (grades / re-uploads) -> MEDIAN of the modal prices.
         Not `first()` (arbitrary order) and not `mean()` (one bad entry drags it).
         With no arrival quantities published we cannot volume-weight.
      c) min > max -> swap (an obvious entry transposition). A modal outside
         [min, max] is kept but flagged; it is used in the spike rule below.
      d) Spikes -> flagged with a TRAILING Hampel filter on log price (30 calendar days,
         robust to the heavy tails of onion prices). A flagged value is treated as an
         entry ERROR only if it is a big (>50%) isolated spike that REVERSES on the next
         trading day (or if modal lies outside that day's [min, max]). Errors become
         missing, never a guess. Everything else - including the Dec-2018 crash, the
         Aug-2020 rally and the Dec-2023 export-ban drop - is kept as a real shock.
         Not a global IQR/z-score: that would delete exactly the crises the model must learn.
         Trade-off, stated openly: "reverses next day" uses ONE day of hindsight. A
         same-day-only rule was tried first and wrongly deleted real crashes/rallies. In
         production this check simply runs with a one-day delay. It touches only the
         few error days; leakage_check.py shows this is the only look-ahead in the pipeline.
      e) Missing calendar days -> forward-fill up to MAX_FFILL_GAP days (Sundays,
         festivals, strikes), flagged `is_imputed`. Not linear interpolation: that
         uses the NEXT observed price and leaks the future. Longer gaps (the 9-month
         Agmarknet-2.0 reporting blackout) are left missing: inventing 9 months of
         prices would be fiction.
      f) Imputed days are never used as forecast targets (see features.py).
    """
    d = df[df["date"] >= pd.Timestamp(C.START_DATE) - pd.Timedelta(days=400)].copy()
    if end is not None:
        d = d[d["date"] <= pd.Timestamp(end)]

    # 0) one variety, mapped across the Agmarknet 2.0 relabelling
    keep = np.zeros(len(d), bool)
    for era, varieties in C.VARIETY.items():
        keep |= ((d["era"] == era) & d["Variety"].isin(varieties)).values
    d = d[keep]

    # a) exact duplicates
    d = d.drop_duplicates(subset=["date", "Variety", "Grade"] + PRICE_COLS)

    # c) min/max transposition
    swap = d["Min_Price"] > d["Max_Price"]
    d.loc[swap, ["Min_Price", "Max_Price"]] = d.loc[swap, ["Max_Price", "Min_Price"]].values

    # b) one row per trading day
    g = d.groupby("date")
    daily = pd.DataFrame({
        "modal": g["Modal_Price"].median(),
        "min": g["Min_Price"].median(),
        "max": g["Max_Price"].median(),
        "n_rows": g.size(),
        "era": g["era"].first(),
    })
    daily.loc[daily["modal"] <= 0, "modal"] = np.nan
    daily["modal_raw"] = daily["modal"]
    daily["outside_range"] = (daily["modal"] < daily["min"]) | (daily["modal"] > daily["max"])

    # d) trailing Hampel: the previous 30 CALENDAR days of trading, today excluded.
    #    Calendar-based so that after a long gap (e.g. Jan-Feb, when summer onion is
    #    sold out) there is no stale reference and nothing gets flagged.
    logp = np.log(daily["modal"])
    win = logp.rolling(f"{C.HAMPEL_DAYS}D", closed="left", min_periods=5)
    med = win.median()
    mad = win.apply(lambda x: np.median(np.abs(x - np.median(x))), raw=True)
    dev = (logp - med).abs()
    daily["flag_spike"] = dev > C.HAMPEL_K * 1.4826 * mad.clip(lower=0.01)
    nxt = logp.shift(-1)
    next_gap = (daily.index.to_series().shift(-1) - daily.index.to_series()).dt.days
    reverts = ((nxt - med).abs() < 0.5 * dev) & (next_gap <= 3)
    isolated_error = daily["flag_spike"] & (dev > np.log(C.SPIKE_MIN_RATIO)) & reverts
    daily["corrected"] = daily["outside_range"] | isolated_error
    daily.loc[daily["corrected"], ["modal", "min", "max"]] = np.nan

    # e) calendar reindex + limited forward fill
    idx = pd.date_range(daily.index.min(), daily.index.max(), freq="D", name="date")
    out = daily.reindex(idx)
    out["is_observed"] = out["modal"].notna()
    out["era"] = out["era"].ffill()
    for c in ["modal", "min", "max"]:
        out[c] = out[c].ffill(limit=C.MAX_FFILL_GAP)
    out["is_imputed"] = ~out["is_observed"] & out["modal"].notna()
    out["in_long_gap"] = out["modal"].isna()

    last_obs = pd.Series(np.where(out["is_observed"], np.arange(len(out)), np.nan), index=idx).ffill()
    out["days_since_trade"] = np.arange(len(out)) - last_obs
    for c in ["n_rows"]:
        out[c] = out[c].fillna(0).astype(int)
    for c in ["flag_spike", "corrected", "outside_range"]:
        out[c] = out[c].eq(True)
    out["y"] = np.log(out["modal"])          # modelling target: log price
    return out


def cleaning_report(daily: pd.DataFrame) -> pd.DataFrame:
    """How many days each cleaning rule touched, inside the study window."""
    w = daily[daily.index >= C.START_DATE]
    return pd.DataFrame({
        "calendar_days": [len(w)],
        "observed_days": [int(w["is_observed"].sum())],
        "forward_filled_days": [int(w["is_imputed"].sum())],
        "left_missing_long_gap": [int(w["in_long_gap"].sum())],
        "spikes_flagged": [int(w["flag_spike"].sum())],
        "spikes_treated_as_errors": [int(w["corrected"].sum())],
        "modal_outside_min_max": [int(w["outside_range"].sum())],
    }).T.rename(columns={0: "days"})
