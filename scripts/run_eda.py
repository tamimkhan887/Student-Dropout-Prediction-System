from __future__ import annotations

import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.data.acquisition import download_oulad_dataset, load_all_raw_tables
from ml.data.eda import run_full_eda

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("run_eda")


def main() -> None:
    raw_dir = PROJECT_ROOT / "data" / "raw"
    figures_dir = PROJECT_ROOT / "docs" / "figures"
    report_json_path = PROJECT_ROOT / "data" / "processed" / "eda_summary.json"

    download_oulad_dataset(raw_dir=raw_dir)
    tables = load_all_raw_tables(raw_dir=raw_dir)
    report = run_full_eda(
        tables=tables,
        figures_dir=figures_dir,
        report_json_path=report_json_path,
    )

    logger.info("Inspected %d tables", len(report["tables"]))
    logger.info("Saved %d figures to %s", len(report["generated_figures"]), figures_dir)
    logger.info("Saved EDA summary JSON to %s", report_json_path)


if __name__ == "__main__":
    main()
