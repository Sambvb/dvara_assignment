"""
Pull raw Agmarknet data for ONE commodity in ONE market and save it untouched.

Source: data.gov.in -> "Variety-wise Daily Market Prices Data of Commodity"
        (resource 35985678-0d79-46b4-9ed6-6f13308a1d24, published by DMI,
        Ministry of Agriculture & Farmers Welfare).

Why pull it with code instead of a manual CSV export?
  - Reproducible: anyone can re-run this and get the same raw file.
  - Auditable: the raw file is saved exactly as the API returned it; every
    cleaning step happens later, in code, where it can be reviewed.

Things discovered while building this (they matter for the analysis):
  * The market was RENAMED when Agmarknet migrated to "Agmarknet 2.0":
      "Lasalgaon"         -> records up to 2025-11-03
      "APMC Lasalgaon "   -> records from 2026-08-01 (note the trailing space)
    so we pull both names and keep the raw name in the `Market` column.
  * The public demo key returns at most 10 records per call and is
    rate-limited (HTTP 429). We therefore page newest-first, stop once we are
    past the study window, cache every page on disk (so a crash can resume),
    and back off politely on 429.

Usage:
    python src/fetch_data.py
Set DATAGOV_API_KEY to use your own key (higher limits).
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import pandas as pd

RESOURCE_ID = "35985678-0d79-46b4-9ed6-6f13308a1d24"
BASE_URL = f"https://api.data.gov.in/resource/{RESOURCE_ID}"
# Public demo key published in data.gov.in's own API documentation.
SAMPLE_KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
CACHE_DIR = RAW_DIR / "_api_pages"

STATE, DISTRICT, COMMODITY = "Maharashtra", "Nashik", "Onion"
MARKET_ALIASES = ["Lasalgaon", "APMC Lasalgaon "]   # old name, Agmarknet-2.0 name
# One extra year before the 2019 study window so year-ago features have history.
FETCH_FROM = datetime(2018, 1, 1)


def _url(market: str, offset: int, api_key: str) -> str:
    params = {
        "api-key": api_key, "format": "json", "limit": 10, "offset": offset,
        "filters[State]": STATE, "filters[District]": DISTRICT,
        "filters[Commodity]": COMMODITY, "filters[Market]": market,
        "sort[Arrival_Date]": "desc",
    }
    return BASE_URL + "?" + urllib.parse.urlencode(params)


def _get(url: str, max_tries: int = 40) -> dict:
    for attempt in range(1, max_tries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "agmarknet-forecast/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            wait = 15 if e.code == 429 else min(60, 2 ** attempt)
        except Exception:
            wait = min(60, 2 ** attempt)
        time.sleep(wait)
    raise RuntimeError(f"Gave up after {max_tries} tries: {url}")


def fetch_market(market: str, api_key: str) -> list[dict]:
    rows, offset, total = [], 0, None
    safe = market.strip().replace(" ", "_")
    while True:
        cache = CACHE_DIR / f"{safe}_{offset:06d}.json"
        if cache.exists():
            page = json.loads(cache.read_text(encoding="utf-8"))
        else:
            page = _get(_url(market, offset, api_key))
            cache.write_text(json.dumps(page), encoding="utf-8")
            time.sleep(0.4)                      # be polite to the API
        total = int(page.get("total", 0))
        recs = page.get("records", [])
        rows.extend(recs)
        if not recs:
            break
        oldest = min(datetime.strptime(r["Arrival_Date"], "%d/%m/%Y") for r in recs)
        if oldest < FETCH_FROM or offset + 10 >= total:
            break
        offset += 10
        if (offset // 10) % 25 == 0:
            print(f"  {market!r}: offset {offset}/{total}, reached {oldest:%Y-%m-%d}", flush=True)
    print(f"{market!r}: kept {len(rows)} of {total} records", flush=True)
    return rows


def main() -> None:
    key = os.environ.get("DATAGOV_API_KEY", SAMPLE_KEY)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for m in MARKET_ALIASES:
        rows += fetch_market(m, key)
    df = pd.DataFrame(rows)
    out = RAW_DIR / "datagov_onion_lasalgaon.csv"
    df.to_csv(out, index=False)
    print(f"Saved {len(df)} raw rows -> {out}")


if __name__ == "__main__":
    main()
