"""
Automated leakage test for the whole pipeline (cleaning + features).

Idea: if nothing peeks at the future, then deleting every raw record after a
cutoff date must leave every cleaned value and every feature ON OR BEFORE the
cutoff exactly unchanged. We run raw -> clean -> features on (a) all data and
(b) data truncated at several cutoffs, and compare.

A centred rolling mean, linear interpolation, a scaler fitted on the full
series, or a two-sided outlier filter would all fail this test.

Known, bounded exception (by design, see data.clean step d): an isolated entry
error is confirmed by its reversal on the NEXT trading day. A cutoff placed on an
error day therefore differs on exactly that one day. The test includes such a
cutoff on purpose and reports the dates that differ, so the exception is
visible rather than hidden.

Run:  python -m src.leakage_check
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import clean, load_raw
from .features import origin_features

CUTOFFS = ["2020-04-15", "2021-10-04", "2023-12-10", "2025-06-30", "2026-09-15",
           "2022-11-10"]          # <- deliberately ON a corrected entry-error day
KNOWN_ERROR_DAYS = {"2022-11-10"}


def check(raw: pd.DataFrame | None = None, cutoffs=CUTOFFS) -> pd.DataFrame:
    raw = load_raw() if raw is None else raw
    full_daily = clean(raw)
    full_feat = origin_features(full_daily)
    rows = []
    for c in cutoffs:
        cut = pd.Timestamp(c)
        d = clean(raw, end=cut)
        f = origin_features(d)
        idx = f.index[f.index <= cut].intersection(full_feat.index)
        a = f.loc[idx].astype(float).values
        b = full_feat.loc[idx].astype(float).values
        same = np.isclose(a, b, equal_nan=True, rtol=1e-9, atol=1e-12)
        bad_cols = [col for col, ok in zip(f.columns, same.all(axis=0)) if not ok]
        bad_dates = list(idx[~same.all(axis=1)].strftime("%Y-%m-%d"))
        rows.append({
            "cutoff": c,
            "rows_compared": len(idx),
            "rows_that_differ": len(bad_dates),
            "differing_dates": ", ".join(bad_dates[:3]) or "-",
            "features_changed": (", ".join(bad_cols[:3]) + (" ..." if len(bad_cols) > 3 else "")) or "none",
            "PASS": not bad_dates,
            "expected_exception": c in KNOWN_ERROR_DAYS,
        })
    return pd.DataFrame(rows).set_index("cutoff")


if __name__ == "__main__":
    res = check()
    with pd.option_context("display.width", 200):
        print(res.to_string())
    unexpected = res[~res["PASS"] & ~res["expected_exception"]]
    assert unexpected.empty, f"LEAKAGE at cutoffs: {list(unexpected.index)}"
    print("\nPASS - apart from the documented one-day error confirmation, no cleaning "
          "or feature step uses information from after its own date.")
