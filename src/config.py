"""Single place for paths and the few numbers that define the experiment."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data" / "raw" / "datagov_onion_lasalgaon.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
FIG_DIR = ROOT / "reports" / "figures"
RESULTS_DIR = ROOT / "reports" / "results"

COMMODITY, MARKET = "Onion", "Lasalgaon"

# ONE variety, followed consistently. Lasalgaon reports two different products:
#   summer / stored rabi onion: "Other" in the legacy feed, "Unhali" in Agmarknet 2.0
#   fresh kharif red onion:     "Red" in both
# They trade at different prices (Red/Other ratio 0.7x-1.3x on days both trade),
# so averaging rows across varieties creates fake jumps whenever the mix changes.
# The summer onion is the market's main series (~10 months a year, most rows).
VARIETY = {"legacy": ["Other"], "agmarknet2": ["Unhali"]}

# Study window. 2019 onward gives ~7 seasonal cycles and contains both big
# policy shocks (Sep-2019 export ban, Dec-2023 -> May-2024 export ban), so the
# backtest is judged on calm *and* crisis periods.
START_DATE = "2019-01-01"

HORIZON = 14                 # forecast the next two weeks (calendar days)
BACKTEST_DAYS = 364          # rolling-origin backtest covers the last 52 weeks
BACKTEST_STEP = 14           # a new forecast origin every 14 days -> 26 folds
INTERVAL = 0.80              # width of the prediction band
SEED = 42

# Cleaning thresholds (justified in data.py)
MAX_FFILL_GAP = 7            # gaps longer than this are flagged as "long gaps"
HAMPEL_DAYS = 30             # trailing calendar window for the robust spike check
HAMPEL_K = 5.0               # flag if |x - median| > K * 1.4826 * MAD
SPIKE_MIN_RATIO = 1.5        # ...an entry error = flagged, >1.5x away from the median, AND reverts next day
FLAT_RUN_MIN = 5             # identical modal price on >= 5 consecutive trading days

# Export-policy events, used ONLY to annotate charts and to explain errors,
# never as model features (a model cannot know a ban is coming).
POLICY_EVENTS = {
    "2019-09-29": "Export ban",
    "2020-09-14": "Export ban",
    "2023-08-19": "40% export duty",
    "2023-12-08": "Export ban",
    "2024-05-04": "Ban lifted",
    "2025-04-01": "Duty removed",
}

# Brand-neutral, colour-blind-validated palette (dataviz reference palette).
COLORS = {
    "surface": "#fcfcfb", "ink": "#0b0b0b", "ink2": "#52514e", "muted": "#8a8984",
    "grid": "#e6e5e1",
    "s1": "#2a78d6", "s2": "#eb6834", "s3": "#1baf7a", "s4": "#eda100",
    "s5": "#e87ba4", "s6": "#008300", "s7": "#6250d6", "s8": "#e34948",
    "critical": "#d03b3b",
}
