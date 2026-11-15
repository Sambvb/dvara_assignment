# Forecasting the onion price at Lasalgaon, two weeks ahead

In this project I forecast the daily **modal price of onion at Lasalgaon APMC** (Nashik, Maharashtra) 14 days ahead. Lasalgaon is Asia's largest onion market. I used Agmarknet data from Jan 2019 to Nov 2026.

📑 **[INDEX.pdf](INDEX.pdf)** lists every file in this submission with a direct link to each one.
📄 **[Write-up (one page, PDF)](reports/write_up.pdf)** · **[Detailed write-up](reports/write_up_detailed.md)** · **[Notebook](notebooks/onion_forecast.ipynb)**

![Two-week forecast vs most recent actuals](reports/figures/fig05_forecast_vs_actuals.png)

## Results

**Test year (Nov 2024 – Oct 2025), rolling-origin backtest, 21 forecasts × 14 days.** I made every modelling choice beforehand on a separate development year and didn't change anything after seeing the test year.

| Model | MAE ₹/qtl | MAPE | Beats naive in |
|---|---|---|---|
| Naive (tomorrow = today) | **169** | **8.9%** | — |
| SARIMAX + Fourier (my selected model) | 188 | 9.7% | 52% of forecasts |
| Weighted ensemble | 193 | 11.5% | 29% |
| XGBoost, direct 14-horizon, L1 loss | 201 | 10.5% | 43% |
| Prophet | 623 | 41.7% | 0% |

**The same XGBoost model under different validation setups:**

| Setup | MAE ₹/qtl |
|---|---|
| Random 80/20 (shuffled) | **188** |
| Random 4-week blocks + 30-day embargo | 279 |
| Chronological 80/20 | 289 |

A shuffled split makes the model look **about 35% better** than it really is. When I added a 30-day embargo, most of that advantage disappeared, which tells me the cause is leakage through neighbouring days. I explain this in detail in the [write-up](reports/write_up_detailed.md).

## What I focused on

- **Understanding the data before modelling it.** By auditing the raw feed I found a silent market rename that hides a 270-day blackout, two onion varieties mixed under one market, and a few entry errors. I separated those errors from real export-ban shocks.
- **No leakage.** I wrote an automated test that re-runs the whole pipeline with the future deleted and checks that no past feature changes.
- **A fair test.** I made all choices on a development year and kept the test year untouched.
- **Honest uncertainty.** My prediction intervals come from backtest errors. After the blackout they cover 88–91% of actuals for a nominal 80%.
- **Reporting what actually happened.** None of my models beats naive on average, and I show where and why they win and lose.

## Project structure

```
INDEX.pdf            clickable index of everything in this submission
data/raw/            raw API dump, never edited (datagov_onion_lasalgaon.csv)
data/processed/      cleaned daily series, with every cleaning flag kept as a column
notebooks/           the full analysis, executed, with all outputs
reports/             write-up (one page), detailed write-up, figures, result tables, HTML copy of the notebook
src/fetch_data.py    download from data.gov.in (paging, rate-limit back-off, resumable cache)
src/data.py          audit of the raw data and the cleaning rules
src/features.py      features for a direct 14-horizon forecast
src/leakage_check.py automated test: deleting the future must not change any past feature
src/models.py        Naive, Seasonal naive, SARIMAX + Fourier, Prophet, XGBoost (direct)
src/evaluate.py      rolling-origin backtest, intervals, random vs time-ordered splits
src/plots.py         all figures
src/make_summary_pdf.py  builds the write-up PDF and the index
run_all.py           runs the whole pipeline end to end
```

## Reproducibility

I produced every number, table and figure in this repository with `python run_all.py` on Python 3.10 (dependencies in `requirements.txt`). The script runs the leakage test, executes the notebook from top to bottom and exports the HTML copy. It takes about 10 minutes. `python run_all.py --refetch` downloads the raw data again from data.gov.in first.

## Data source

* **Source:** data.gov.in, *Variety-wise Daily Market Prices Data of Commodity* (resource `35985678-0d79-46b4-9ed6-6f13308a1d24`, published by DMI, Ministry of Agriculture & Farmers Welfare). Filters: Maharashtra → Nashik → Onion → Lasalgaon.
* The market was **renamed** in the Agmarknet 2.0 migration (`Lasalgaon` → `APMC Lasalgaon `, with a trailing space), so I pulled both names. Nothing is published between 4 Nov 2025 and 31 Jul 2026.
* I tried the CEDA Agmarknet tool first. Its downloads need an e-mail OTP login, and its internal API returned HTTP 500/504 errors for historical arrivals, so I couldn't use it reproducibly.
