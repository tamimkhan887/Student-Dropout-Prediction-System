from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.data.acquisition import load_raw_dataset
from ml.features.engineering import build_feature_dataset

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("run_feature_engineering")


def main() -> None:
    raw_dir = PROJECT_ROOT / "data" / "raw"
    processed_dir = PROJECT_ROOT / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    raw_df = load_raw_dataset(raw_dir=raw_dir)
    features_df = build_feature_dataset(raw_df=raw_df, include_sensitive_features=False)

    output_csv = processed_dir / "features_kaggle_dropout.csv"
    features_df.to_csv(output_csv, index=False)

    summary = {
        "include_sensitive_features": False,
        "num_rows": len(features_df),
        "num_columns": int(features_df.shape[1]),
        "columns": list(features_df.columns),
        "target_distribution": {
            "dropped_out_1": int((features_df["target"] == 1).sum()),
            "retained_0": int((features_df["target"] == 0).sum()),
        },
        "output_csv": str(output_csv.relative_to(PROJECT_ROOT).as_posix()),
    }
    (processed_dir / "features_kaggle_dropout_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    logger.info("Saved feature dataset to %s (%d rows, %d cols)", output_csv, len(features_df), features_df.shape[1])


if __name__ == "__main__":
    main()
