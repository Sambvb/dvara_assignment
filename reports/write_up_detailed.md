# Forecasting the Lasalgaon onion price two weeks ahead: write-up

**What I forecast:** the daily modal price of onion at Lasalgaon APMC (Nashik), the national onion benchmark, from Jan 2019 to Nov 2026. I pulled the data with code from the official data.gov.in Agmarknet release, so it can be reproduced. **How:** I compared a naive baseline with three model families (SARIMAX, Prophet and XGBoost). I made every choice on a development year and kept a separate test year untouched for reporting.

### 1. What was unusual in the raw data, and how I handled it
- **A 270-day blackout.** In the Agmarknet 2.0 migration the market was renamed (`Lasalgaon` → `APMC Lasalgaon `, with a trailing space). The old name stops on 3 Nov 2025, and nothing is published until 1 Aug 2026. I fetched both names and **left the gap missing** rather than inventing 9 months of prices.
- **Two products under one market.** Summer (rabi) onion (`Other`, renamed `Unhali`) and fresh kharif onion (`Red`) differ by more than 20% on 250 of the 484 days both trade. A cross-variety median creates fake jumps: −42% on 25 Oct 2024 came purely from two Red rows. I **followed one variety** (summer onion) throughout.
- **Duplicates:** 503 days have more than one row, and on 6 days the same variety has conflicting prices. I took the **median** of the day's rows. `first()` would be arbitrary, `mean()` is dragged by one bad entry, and there are no arrival volumes to weight by.
- **Gaps:** Sunday closures, festival, COVID and strike closures of up to 16 days, and Jan–Feb, when stored onion is sold out. Gaps of 7 days or less are **forward-filled and flagged**. I didn't interpolate, because interpolation reads the next price and leaks the future. Longer gaps stay missing, and **filled-in days are never used as targets.**
- **Spikes:** I flagged them with a trailing robust (Hampel) filter. Only isolated spikes of more than 50% that **reverse the next day** were treated as entry errors: 3 days, including +172% on 10 Nov 2022. Real shocks, such as the −42% on the day of the Dec-2023 export ban, were kept. A global IQR rule would have deleted the very crises the model has to learn. *Trade-off:* "reverses the next day" uses one day of hindsight. An automated test shows it's the only look-ahead in the pipeline.

### 2. The features I built, and why
The setup is **direct multi-horizon**: one model per day ahead (1 to 14), and the target is the **h-day log change**, not the price level. Trees can't extrapolate to new price levels, and a recursive forecast compounds its own errors. The features are lags (0 to 28 days), trailing rolling mean, std, min and max (7, 14 and 30 days), momentum, distance from the 365-day mean, the year-ago change, the day's min–max spread, data-quality flags, and calendar facts about the *target* day, including an **onion crop-season indicator** (late-kharif, rabi glut, lean storage season, kharif). I rejected export-ban dummies, because nobody knows a ban is coming, and centred windows, because they look ahead. Training rows are used only if their **target date is on or before the forecast date.** **Leakage test:** I re-ran the whole pipeline with all data after a cutoff deleted, and every value on or before the cutoff is unchanged at 5 of 5 cutoffs. The one deliberately placed on an error day differs on exactly that day.

### 3. Two ways of validating, and why their results differ
**Time-ordered (rolling origin).** I used 21 forecast dates, every 14 days from Nov 2024 to Oct 2025, with each model re-trained on the past only. All choices were made beforehand on a separate development year: XGBoost's L1 loss (MAE ₹383 vs ₹422 for L2), the ensemble weights, and the selected model, **SARIMAX** (₹318 vs ₹322 for naive).

| Test year, MAE ₹/qtl (MAPE) | Naive | SARIMAX | XGBoost | Weighted ensemble | Prophet |
|---|---|---|---|---|---|
| 14 horizons pooled | **169 (8.9%)** | 188 (9.7%) | 201 (10.5%) | 194 (11.5%) | 623 (41.7%) |

None of the models beats "tomorrow = today" overall. SARIMAX is more accurate than naive in **52% of forecasts**, mostly calm months, where its error is often half naive's. It loses big in shock weeks, such as Nov 2024 at ₹5,400 per quintal, and those dominate a ₹-based average. Prophet's trend extrapolation fails on mean-reverting prices. After the blackout (Sep–Oct 2026, never used for any choice), the 80% intervals built from test-year errors cover **88%** (SARIMAX) and **91%** (XGBoost) of actuals, so they are honest and slightly conservative.

**Random 80/20 vs time-ordered, same XGBoost:**

| Setup | MAE ₹/qtl | MAPE |
|---|---|---|
| Random 80/20 (shuffled) | **188** | **9.1%** |
| Random blocks + 30-day embargo | 279 | 13.8% |
| Chronological 80/20 (same rows, same ratio) | 289 | 12.6% |

Shuffling makes the same model look **about 35% better** (₹188 vs ₹289). Prices are strongly autocorrelated, so a shuffled test day has its neighbours in training, and their lags and rolling windows nearly contain the answer. The model is interpolating, not forecasting. It also trains on the *future* of each test day, including the peaks of crises. Proof: holding out random 4-week blocks and removing training rows within 30 days of any test day removes most of the advantage (₹279), even though that split is still random. The random split's MAE is close to the rolling backtest's ₹201 only because the test year was a cheap, calm year. In percentage terms the gap remains (9.1% vs 10.5–12.6%).

### 4. What I would do differently with more time
**Add supply-side drivers that are known in advance**: daily arrivals at Lasalgaon and neighbouring markets (Pimpalgaon, Nashik), Nashik monsoon rainfall, and stock levels. Every large forecast miss was a supply or policy shock that price history sees only after it happens. Arrivals weren't in the data.gov.in release, and CEDA's arrivals API returned server errors, so I'd source them from the Agmarknet 2.0 reports or a CEDA login. I'd then train a model that switches to wider intervals when arrivals fall sharply.

*Plot:* `reports/figures/fig05_forecast_vs_actuals.png`. Forecast made on 21 Oct 2026 vs actuals for 22 Oct – 4 Nov 2026, plus the next 14 days.
