"""
Reproduce every number and figure with one command:

    python run_all.py            # uses data/raw/ if present, otherwise downloads it
    python run_all.py --refetch  # force a fresh download from data.gov.in

Steps: (1) fetch raw data, (2) run the automated leakage test, (3) execute the
notebook top-to-bottom (all tables, figures and results are regenerated), and
(4) export it to HTML so it can be read without Jupyter.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NB = ROOT / "notebooks" / "onion_forecast.ipynb"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refetch", action="store_true")
    args = ap.parse_args()
    t0 = time.time()

    raw = ROOT / "data" / "raw" / "datagov_onion_lasalgaon.csv"
    if args.refetch or not raw.exists():
        print("[1/4] Downloading raw data from data.gov.in ...")
        subprocess.run([sys.executable, str(ROOT / "src" / "fetch_data.py")], check=True)
    else:
        print(f"[1/4] Raw data present: {raw.relative_to(ROOT)}")

    print("[2/4] Leakage test ...")
    subprocess.run([sys.executable, "-m", "src.leakage_check"], check=True, cwd=ROOT)

    print("[3/4] Executing notebook (about 10 minutes) ...")
    import nbformat
    from nbconvert.preprocessors import ExecutePreprocessor
    nb = nbformat.read(NB, as_version=4)
    ExecutePreprocessor(timeout=3600, kernel_name="python3").preprocess(
        nb, {"metadata": {"path": str(NB.parent)}})
    nbformat.write(nb, NB)

    print("[4/4] Exporting HTML ...")
    from nbconvert import HTMLExporter
    html, _ = HTMLExporter().from_notebook_node(nb)
    (ROOT / "reports" / "onion_forecast.html").write_text(html, encoding="utf-8")
    print(f"Done in {(time.time() - t0) / 60:.1f} min. Figures: reports/figures/, "
          f"tables: reports/results/, notebook: {NB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
