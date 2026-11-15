"""Builds the two PDFs of my submission:

    reports/write_up.pdf           one-page write-up of the whole project
    INDEX.pdf                      index of every file, with a link to each

Run from the repo root:  python src/make_summary_pdf.py
"""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "reports" / "write_up.pdf"
INDEX = ROOT / "INDEX.pdf"
FIG = ROOT / "reports" / "figures" / "fig05_forecast_vs_actuals.png"
REPO = "https://github.com/Sambvb/dvara_assignment"
DATASET_PAGE = "https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity"

# Calibri has the rupee glyph; fall back to Helvetica + "Rs" elsewhere.
FONTS = Path("C:/Windows/Fonts")
try:
    pdfmetrics.registerFont(TTFont("Body", str(FONTS / "calibri.ttf")))
    pdfmetrics.registerFont(TTFont("Body-B", str(FONTS / "calibrib.ttf")))
    pdfmetrics.registerFont(TTFont("Body-I", str(FONTS / "calibrii.ttf")))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-B", italic="Body-I", boldItalic="Body-B")
    F, FB, RS = "Body", "Body-B", "\u20b9"
except Exception:
    F, FB, RS = "Helvetica", "Helvetica-Bold", "Rs "

NAVY = colors.HexColor("#1F3A5F")
TEAL = colors.HexColor("#0F766E")
LIGHT = colors.HexColor("#EEF3F8")
STRIPE = colors.HexColor("#F7F9FB")
GRID = colors.HexColor("#C9D3DE")
GOLD = colors.HexColor("#FFF4D6")

body = ParagraphStyle("body", fontName=F, fontSize=7.6, leading=9.1, alignment=TA_LEFT)
cell = ParagraphStyle("cell", parent=body, fontSize=7.2, leading=8.5)
cellh = ParagraphStyle("cellh", parent=cell, fontName=FB, textColor=colors.white)
h1 = ParagraphStyle("h1", fontName=FB, fontSize=8.8, leading=10.5, textColor=colors.white)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=8, bulletIndent=1)


# ---------------------------------------------------------------- helpers
def hi(text):
    """Highlight a technique / model name."""
    return f'<font name="{FB}" color="#0F766E">{text}</font>'


def b(text):
    return f'<font name="{FB}">{text}</font>'


def link(href, label):
    return f'<link href="{href}" color="#1D4ED8"><u>{label}</u></link>'


def gh(path, label=None, folder=False):
    """Link to a file (or folder) in the GitHub repo."""
    kind = "tree" if folder else "blob"
    return link(f"{REPO}/{kind}/main/{path}", label or path)


def section(title, width):
    t = Table([[Paragraph(title, h1)]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    return t


def title_band(title, subtitle, width):
    t = Table([
        [Paragraph(f'<font name="{FB}" size="14" color="white">{title}</font>', body)],
        [Paragraph(f'<font color="#DCE6F0">{subtitle}</font>', body)],
    ], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (0, 0), 5), ("BOTTOMPADDING", (0, -1), (-1, -1), 5),
        ("LINEBELOW", (0, -1), (-1, -1), 2.5, TEAL),
    ]))
    return t


def grid(rows, widths, highlight_rows=()):
    data = [[Paragraph(c, cellh) for c in rows[0]]] + \
           [[Paragraph(c, cell) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 1.3), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), STRIPE))
    for i in highlight_rows:
        style.append(("BACKGROUND", (0, i), (-1, i), GOLD))
    t.setStyle(TableStyle(style))
    return t


def bullets(items):
    return [Paragraph(x, bullet, bulletText="\u2022") for x in items]


def side_by_side(left, right, half, gap):
    t = Table([[left, right]], colWidths=[half + gap / 2, half + gap / 2])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (0, 0), gap / 2), ("RIGHTPADDING", (1, 0), (1, 0), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return t


def new_doc(path, title, top=9):
    return SimpleDocTemplate(str(path), pagesize=A4, leftMargin=11 * mm, rightMargin=11 * mm,
                             topMargin=top * mm, bottomMargin=8 * mm, title=title)


# ---------------------------------------------------------------- one-page write-up
def build_summary():
    doc = new_doc(SUMMARY, "Forecasting the Lasalgaon onion price - write-up")
    W = doc.width
    gap = 4 * mm
    half = (W - gap) / 2
    s = [title_band(
        "Forecasting the Lasalgaon Onion Price, Two Weeks Ahead",
        f"Write-up  |  Data: <b>Agmarknet (data.gov.in)</b> variety-wise daily prices, "
        f"<b>Lasalgaon APMC, Nashik</b>, Jan 2019 to Nov 2026  |  Target: daily modal price in {RS}/quintal, 14 days ahead",
        W), Spacer(1, 3)]

    # key numbers
    kpis = [
        (f"{RS}169 vs {RS}188", "Test-year MAE: Naive vs SARIMAX"),
        ("52%", "Forecasts where SARIMAX beats naive"),
        (f"{RS}188 vs {RS}289", "XGBoost: random vs time-ordered split"),
        ("88% / 91%", "80% interval coverage (SARIMAX / XGBoost)"),
        ("5 / 5", "Leakage-test cutoffs passed"),
    ]
    kw = W / len(kpis)
    kt = Table([[Paragraph(f'<font name="{FB}" size="10.5" color="#1F3A5F">{v}</font><br/>'
                           f'<font size="6.6" color="#475569">{l}</font>', body) for v, l in kpis]],
               colWidths=[kw] * len(kpis))
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("LINEAFTER", (0, 0), (-2, -1), 0.6, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    s += [kt, Spacer(1, 4)]

    # 1. data
    s += [section("1.  What I found in the raw data, and how I handled it", W), Spacer(1, 1.5)]
    s.append(grid([
        ["Issue", "What I found", "What I did", "Why not the obvious alternative"],
        [b("Reporting blackout"), "Agmarknet 2.0 renamed the market (<i>Lasalgaon</i> to <i>APMC Lasalgaon</i>). "
         "No data from 3 Nov 2025 to 1 Aug 2026 (<b>270 days</b>).",
         "Fetched both names. " + hi("Left the gap missing."), "Filling 9 months would mean inventing prices."],
        [b("Two products mixed"), "Summer onion (<i>Other / Unhali</i>) and kharif <i>Red</i> differ by &gt;20% "
         "on 250 of 484 shared days.", hi("Followed one variety") + " (summer onion) throughout.",
         "A cross-variety median creates fake jumps (-42% on 25 Oct 2024)."],
        [b("Duplicates"), "503 days with several rows; 6 days with conflicting prices.",
         "Took the " + hi("median") + " of the day's rows; dropped exact duplicates.",
         "first() is arbitrary; mean() is dragged by one bad row; no volumes to weight by."],
        [b("Missing dates"), "Sundays, festivals, strikes, COVID (gaps up to 16 days); no stock in Jan-Feb.",
         hi("Forward-filled up to 7 days") + " and flagged them. Longer gaps stay missing. Filled days are "
         "<b>never used as targets</b>.", hi("Interpolation") + " reads the next price, so it leaks the future."],
        [b("Spikes / outliers"), "Flagged with a trailing " + hi("Hampel filter") + " (30 days, log price).",
         "Only isolated &gt;50% spikes that reverse the next day became missing (3 days, e.g. +172% on 10 Nov 2022). "
         "Kept real shocks.", "A global IQR / z-score rule would delete the export-ban and crash periods."],
        [b("Entry errors / flat runs"), "Checked min &gt; max and modal outside [min, max]. "
         "Flat stretches (5+ identical prices): <b>none</b>.", "Swapped min/max; set out-of-range modal to missing.",
         "No flat runs, so no sign of stale copy-forward reporting."],
    ], [0.13 * W, 0.29 * W, 0.30 * W, 0.28 * W]))
    s.append(Spacer(1, 4))

    # 2. features + models
    feat = grid([
        ["Feature group", "Features (all use past data only)"],
        [b("Lags"), "Log price lags 0 to 28 days"],
        [b("Rolling stats"), "Mean, std, min, max over 7 / 14 / 30 days"],
        [b("Level & momentum"), "Momentum, distance from 365-day mean, year-ago change"],
        [b("Market spread"), "Day's min-max spread"],
        [b("Data quality"), "is_imputed, days_since_trade, imputed share (7 d)"],
        [b("Calendar (target day)"), hi("Onion crop-season indicator") + ": late-kharif, rabi glut, lean storage, kharif"],
        [b("Rejected"), "Export-ban dummies (not known in advance); centred windows (look ahead)"],
    ], [0.30 * half, 0.70 * half], highlight_rows=(7,))
    models = grid([
        ["Model", "Why I used it / key setting"],
        [hi("Naive"), "Tomorrow = today. The baseline every model has to beat"],
        [hi("Seasonal naive"), "Same day last year. A sanity check"],
        [hi("SARIMAX + Fourier"), "Yearly seasonality through Fourier terms. <b>My selected model</b> (best on the development year)"],
        [hi("XGBoost"), "Direct 14-horizon (one model per day ahead), " + b("L1 loss") + f" (dev MAE {RS}383 vs {RS}422 for L2)"],
        [hi("Prophet"), "Trend + seasonality benchmark"],
        [hi("Weighted ensemble"), "Naive + SARIMAX + XGBoost + Prophet, " + b("inverse-MAE weights") + " fixed on the development year"],
    ], [0.30 * half, 0.70 * half])
    s.append(side_by_side([section("2a.  Features I built", half), Spacer(1, 1.5), feat],
                          [section("2b.  Models I compared", half), Spacer(1, 1.5), models], half, gap))
    s.append(Spacer(1, 2))
    s += bullets([
        b("Setup:") + " I used " + hi("direct multi-horizon") + " forecasting with the " + hi("h-day log change")
        + " as the target, because trees cannot extrapolate price levels and recursive forecasts compound their own errors.",
        b("Leakage:") + " a training row is used only if its target date is on or before the forecast date. My "
        + hi("truncation test") + " re-runs the pipeline with all later data deleted and gets identical features at "
        "<b>5 of 5 cutoffs</b>. The only look-ahead is the deliberate 1-day check on spikes.",
    ])
    s.append(Spacer(1, 4))

    # 3. validation
    res = grid([
        ["Test year (Nov 2024 to Oct 2025)", f"MAE {RS}/qtl", "MAPE", "Beats naive"],
        [hi("Naive"), f"<b>{RS}169</b>", "<b>8.9%</b>", "-"],
        [hi("SARIMAX") + " (selected)", f"{RS}188", "9.7%", "<b>52%</b>"],
        [hi("Weighted ensemble"), f"{RS}193", "11.5%", "29%"],
        [hi("XGBoost"), f"{RS}201", "10.5%", "43%"],
        [hi("Prophet"), f"{RS}623", "41.7%", "0%"],
    ], [0.43 * half, 0.21 * half, 0.16 * half, 0.20 * half], highlight_rows=(1, 2))
    split = grid([
        ["Same XGBoost, different validation", f"MAE {RS}/qtl", "MAPE"],
        [hi("Random 80/20") + " (shuffled)", f"<b>{RS}188</b>", "<b>9.1%</b>"],
        ["Random 4-week blocks + 30-day embargo", f"{RS}279", "13.8%"],
        [hi("Chronological 80/20") + " (same rows)", f"{RS}289", "12.6%"],
        [hi("Rolling-origin backtest"), f"{RS}201", "10.5%"],
    ], [0.58 * half, 0.22 * half, 0.20 * half], highlight_rows=(1, 3))
    left = [section("3a.  Testing in time order (rolling origin)", half), Spacer(1, 1.5), res, Spacer(1, 2)] + bullets([
        "I made 21 forecasts, one every 14 days, retraining each model on the past only. I made all choices on a "
        "separate " + b("development year") + " and never touched the test year.",
        "SARIMAX wins in calm months (often half naive's error) but loses big in shock weeks, which dominate a "
        f"{RS} average. Prophet's trend extrapolation fails on mean-reverting prices.",
    ])
    right = [section("3b.  Random 80/20 vs time order: why they differ", half), Spacer(1, 1.5), split, Spacer(1, 2)] + bullets([
        b("Shuffling looks ~35% better") + f" ({RS}188 vs {RS}289). Prices are autocorrelated, so a shuffled test "
        "day has its neighbours in training: the lags and rolling windows nearly contain the answer, and the model "
        "trains on each test day's future.",
        "When I added a " + hi("30-day embargo") + ", most of that advantage disappeared even though the split was still random.",
    ])
    s.append(side_by_side(left, right, half, gap))
    s.append(Spacer(1, 4))

    # 4. plot
    s += [section("4.  My two-week forecast against the latest actuals", W), Spacer(1, 2)]
    img_w = 0.52 * W
    img = Image(str(FIG), width=img_w, height=img_w * 715 / 1642)
    side = bullets([
        b("Forecast made on 21 Oct 2026") + ", compared with actuals for 22 Oct to 4 Nov 2026 (grey band).",
        b("Next 14 days") + f" (5 to 18 Nov 2026, dashed): SARIMAX expects a gentle easing from about "
        f"<b>{RS}4,085</b> to <b>{RS}3,735</b>/qtl.",
        "I built the " + hi("80% prediction intervals") + " from backtest errors. After the blackout "
        "(Sep to Oct 2026, never used for any choice) they cover <b>88%</b> (SARIMAX) and <b>91%</b> (XGBoost) "
        "of actuals, so they are honest and slightly conservative.",
    ])
    plot = Table([[img, side]], colWidths=[img_w, W - img_w])
    plot.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("LEFTPADDING", (1, 0), (1, 0), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                              ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    s += [plot, Spacer(1, 4)]

    # 5. takeaways
    s += [section("5.  What I took away", W), Spacer(1, 1.5)]
    s += bullets([
        "None of my models beats " + hi("naive") + " on pooled MAE in this shock-driven market, and I report that as it is.",
        "I picked " + hi("SARIMAX") + ": it wins 52% of forecasts and its intervals are well calibrated.",
        "A " + hi("random split") + " overstates accuracy by about 35%; only " + hi("time-ordered") + " validation reflects real use.",
        b("With more time") + ", I would add supply-side data (daily arrivals at Lasalgaon and nearby markets, rainfall and "
        "stock levels), because every big forecast miss was a supply or policy shock that price history only shows after it happens.",
    ])
    doc.build(s)
    print(f"wrote {SUMMARY}")


# ---------------------------------------------------------------- index
def build_index():
    doc = new_doc(INDEX, "Forecasting the Lasalgaon onion price - index", top=11)
    W = doc.width
    s = [title_band(
        "Forecasting the Lasalgaon Onion Price: Index",
        "Task 1, Commodity Price Forecasting  |  Repository: "
        f'<link href="{REPO}" color="#FDE68A"><u>{REPO.replace("https://", "")}</u></link>', W), Spacer(1, 6)]

    s.append(Paragraph(
        "This is my submission for Task 1. I forecast the daily " + b("modal price of onion at Lasalgaon APMC") +
        " (Nashik), Asia's largest onion market, " + b("14 days ahead") + ", using Agmarknet data from Jan 2019 to "
        "Nov 2026. I listed everything I submitted below, with a link to each file. The "
        + b("write-up") + " covers the whole project on one page; the " + b("notebook") + " has every detail.",
        ParagraphStyle("intro", parent=body, fontSize=8.4, leading=11)))
    s.append(Spacer(1, 7))

    groups = [
        ("Write-up and overview", [
            ("Write-up", "The whole project on one page: data issues, features, validation results and the gap, what I would do with more time",
             gh("reports/write_up.pdf")),
            ("Detailed write-up", "Longer version of the write-up, with more detail on each decision",
             gh("reports/write_up_detailed.md")),
            ("README", "Overview of the project and the main results", gh("README.md")),
        ]),
        ("Full analysis", [
            ("Notebook", "My full analysis from raw data to forecast, executed, with all outputs",
             gh("notebooks/onion_forecast.ipynb") + "<br/>" +
             link(f"https://nbviewer.org/github/Sambvb/dvara_assignment/blob/main/notebooks/onion_forecast.ipynb",
                  "same notebook in nbviewer (loads faster)")),
            ("Notebook as HTML", "The same notebook as a web page, readable without Python",
             gh("reports/onion_forecast.html")),
        ]),
        ("Data", [
            ("Source dataset", "Variety-wise Daily Market Prices of Commodity (DMI), on data.gov.in. "
             "Resource ID 35985678-0d79-46b4-9ed6-6f13308a1d24", link(DATASET_PAGE, "data.gov.in dataset page")),
            ("Raw data", "Rows exactly as I downloaded them from the API, before any cleaning",
             gh("data/raw/datagov_onion_lasalgaon.csv")),
            ("Processed data", "My cleaned series: one row per calendar day, with every cleaning flag as a column",
             gh("data/processed/lasalgaon_onion_daily_clean.csv")),
        ]),
        ("Code", [
            ("Data download", "Pulls the series from the data.gov.in API under both market names",
             gh("src/fetch_data.py")),
            ("Audit and cleaning", "Inspection of the raw data and all my cleaning rules", gh("src/data.py")),
            ("Features", "Features for a direct 14-horizon forecast", gh("src/features.py")),
            ("Models", "Naive, Seasonal naive, SARIMAX + Fourier, Prophet, XGBoost", gh("src/models.py")),
            ("Evaluation", "Rolling-origin backtest, intervals, random vs time-ordered splits", gh("src/evaluate.py")),
            ("Leakage test", "Re-runs the pipeline with the future deleted and checks nothing in the past changes",
             gh("src/leakage_check.py")),
            ("Figures and PDFs", "All plots, plus the script behind this index and the summary",
             gh("src/plots.py") + " · " + gh("src/make_summary_pdf.py")),
            ("Full pipeline", "Leakage test, notebook execution and HTML export in one run",
             gh("run_all.py") + " · " + gh("requirements.txt")),
        ]),
        ("Results", [
            ("Test-year results", "MAE, RMSE, MAPE and win rate vs naive for every model",
             gh("reports/results/test_year_summary.csv", "test_year_summary.csv")),
            ("Random vs time-ordered", "The same XGBoost model under four validation setups",
             gh("reports/results/random_vs_time_split.csv", "random_vs_time_split.csv")),
            ("Next 14 days", "My forecast for 5 to 18 Nov 2026 with 80% intervals",
             gh("reports/results/next_14_days_forecast.csv", "next_14_days_forecast.csv")),
            ("Leakage test results", "Outcome at each cutoff date",
             gh("reports/results/leakage_check.csv", "leakage_check.csv")),
            ("All result tables", "Development year, post-blackout check, per-horizon errors, predictions",
             gh("reports/results", "reports/results/", folder=True)),
        ]),
        ("Figures", [
            ("Price history", "Modal price 2019 to 2026, with the reporting blackout marked",
             gh("reports/figures/fig01_price_history.png", "fig01_price_history.png")),
            ("Missing days", "Missing days by gap length and by weekday (Sunday closures)",
             gh("reports/figures/fig02_missing_days.png", "fig02_missing_days.png")),
            ("Error by horizon", "How the error grows from 1 to 14 days ahead",
             gh("reports/figures/fig03_error_by_horizon.png", "fig03_error_by_horizon.png")),
            ("Backtest paths", "Rolling-origin forecasts against actuals in the test year",
             gh("reports/figures/fig04_backtest_paths.png", "fig04_backtest_paths.png")),
            ("Forecast vs actuals", "My two-week forecast against the latest actuals",
             gh("reports/figures/fig05_forecast_vs_actuals.png", "fig05_forecast_vs_actuals.png")),
            ("Random vs time split", "The validation gap, side by side",
             gh("reports/figures/fig06_random_vs_time_split.png", "fig06_random_vs_time_split.png")),
            ("Feature importance", "What drives XGBoost at 1 and 14 days ahead",
             gh("reports/figures/fig07_feature_importance.png", "fig07_feature_importance.png")),
        ]),
    ]
    rows, group_rows = [["Item", "What it contains", "Link"]], []
    for g, items in groups:
        group_rows.append(len(rows))
        rows.append([g, "", ""])
        rows += [[b(n), d, l] for n, d, l in items]
    data = [[Paragraph(c, cellh) for c in rows[0]]] + [[Paragraph(c, cell) for c in r] for r in rows[1:]]
    for i in group_rows:
        data[i] = [Paragraph(f'<font name="{FB}" size="8" color="#1F3A5F">{rows[i][0]}</font>', cell), "", ""]
    t = Table(data, colWidths=[0.20 * W, 0.47 * W, 0.33 * W])
    st = [
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 1), (0, -1), 12),
    ]
    for i in group_rows:
        st += [("SPAN", (0, i), (-1, i)), ("BACKGROUND", (0, i), (-1, i), LIGHT),
               ("LEFTPADDING", (0, i), (0, i), 4)]
    t.setStyle(TableStyle(st))
    s += [t, Spacer(1, 7)]
    s.append(Paragraph(
        "I generated every number, table and figure in this repository with " + b("run_all.py") +
        " (Python 3.10), so the whole analysis can be re-run from the raw data.",
        ParagraphStyle("foot", parent=body, fontSize=7.6, textColor=colors.HexColor("#475569"))))
    doc.build(s)
    print(f"wrote {INDEX}")


if __name__ == "__main__":
    build_summary()
    build_index()
