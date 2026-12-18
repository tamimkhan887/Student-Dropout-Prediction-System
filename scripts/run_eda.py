from __future__ import annotations

import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.data.acquisition import download_kaggle_dataset, load_raw_dataset
from ml.data.eda import run_full_eda

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("run_eda")


def main() -> None:
    raw_dir = PROJECT_ROOT / "data" / "raw"
    figures_dir = PROJECT_ROOT / "docs" / "figures"
    report_json_path = PROJECT_ROOT / "data" / "processed" / "eda_summary.json"

    download_kaggle_dataset(raw_dir=raw_dir)
    df = load_raw_dataset(raw_dir=raw_dir)
    report = run_full_eda(df=df, figures_dir=figures_dir, report_json_path=report_json_path)

    logger.info("Inspected %d rows x %d cols", report["dataset"]["num_rows"], report["dataset"]["num_cols"])
    logger.info("Target: %s", report["target_analysis"])
    logger.info("Saved %d figures to %s", len(report["generated_figures"]), figures_dir)


if __name__ == "__main__":
    main()
