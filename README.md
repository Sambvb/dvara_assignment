# Lasalgaon onion price — 14-day forecast

Forecasting the daily **modal price of onion at Lasalgaon APMC** (Nashik, Maharashtra), Asia's largest onion market, two weeks ahead, using Agmarknet data from 2019 to Nov 2026.

![Two-week forecast vs most recent actuals](reports/figures/fig05_forecast_vs_actuals.png)

## Results at a glance

**Test year (Nov 2024 – Oct 2025), rolling-origin backtest, 21 forecasts × 14 days.** All choices were made beforehand on a separate development year.

| Model | MAE ₹/qtl | MAPE | Beats naive in |
|---|---|---|---|
| Naive (tomorrow = today) | **169** | **8.9%** | — |
| SARIMAX + Fourier (selected on the development year) | 188 | 9.7% | 52% of forecasts |
| Weighted ensemble (weights from the development year) | 193 | 11.5% | 29% |
| XGBoost, direct 14-horizon, L1 loss | 201 | 10.5% | 43% |
| Prophet | 623 | 41.7% | 0% |

**Same XGBoost model, different validation:**

| Setup | MAE ₹/qtl |
|---|---|
| Random 80/20 (shuffled) | **188** |
| Random 4-week blocks + 30-day embargo | 279 |
| Chronological 80/20 | 289 |

Shuffling makes the model look **about 35% better** than it is. The embargo removes most of that advantage, which shows the cause is leakage through neighbouring days. Full explanation: [`reports/writeup.md`](reports/writeup.md).

**What makes this analysis careful:**
- Data problems were found by auditing, not assumed: a silent market rename hiding a 270-day blackout, two onion varieties mixed under one market, and entry errors separated from real export-ban shocks.
- An automated **leakage test** covers the whole pipeline.
- **Model choices were made on a development year**, and the test year was never touched.
- Prediction intervals come from backtest errors and cover 88–91% out of sample for a nominal 80%.
- The result is reported honestly: naive is not beaten on average, and the write-up explains where and why the models win and lose.

## Deliverables

| What | Where |
|---|---|
| One-page write-up | [`reports/writeup.md`](reports/writeup.md) |
| Code: full narrative notebook (executed, with outputs) | [`notebooks/onion_forecast.ipynb`](notebooks/onion_forecast.ipynb) · HTML copy: [`reports/onion_forecast.html`](reports/onion_forecast.html) |
| Code: reusable modules | [`src/`](src/) |
| Plot: two-week forecast vs most recent actuals | [`reports/figures/fig05_forecast_vs_actuals.png`](reports/figures/fig05_forecast_vs_actuals.png) |
| All result tables (CSV) | [`reports/results/`](reports/results/) |

## How to run

```bash
pip install -r requirements.txt      # Python 3.10
python run_all.py                    # leakage test + executes the notebook + HTML export (~10 min)
python run_all.py --refetch          # same, but first re-downloads the raw data from data.gov.in
python -m src.leakage_check          # just the automated leakage test
```

## Repository layout

```
data/raw/            raw API dump, never edited (datagov_onion_lasalgaon.csv)
data/processed/      cleaned daily series with every cleaning flag kept as a column
src/fetch_data.py    reproducible download from data.gov.in (paging, rate-limit back-off, resumable cache)
src/data.py          Step 1 audit + Step 2 cleaning (each rule documents "why not the obvious alternative")
src/features.py      Step 3 features for a direct 14-horizon forecast + leakage audit table
src/leakage_check.py automated test: truncating the future must not change any past feature
src/models.py        Step 4: Naive, Seasonal naive, SARIMAX+Fourier, Prophet, XGBoost (direct)
src/evaluate.py      Step 5: rolling-origin backtest, intervals, random vs time-ordered splits
src/plots.py         all figures (colour-blind-safe palette)
notebooks/           the narrative, step by step
reports/             write-up, figures, result tables, HTML export of the notebook
run_all.py           one command to reproduce everything
```

## Data provenance

* **Source:** data.gov.in, *Variety-wise Daily Market Prices Data of Commodity* (resource `35985678-0d79-46b4-9ed6-6f13308a1d24`, published by DMI, Ministry of Agriculture & Farmers Welfare). Filters: Maharashtra → Nashik → Onion → Lasalgaon.
* The market was **renamed** in the Agmarknet 2.0 migration (`Lasalgaon` → `APMC Lasalgaon `, with a trailing space), so both names are pulled. Nothing is published between 4 Nov 2025 and 31 Jul 2026.
* The CEDA Agmarknet tool was tried first. Its downloads need an e-mail OTP login, and its internal API returned HTTP 500/504 errors for historical arrivals, so it couldn't be used reproducibly.
