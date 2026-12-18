from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.data.acquisition import download_kaggle_dataset, load_raw_dataset
from ml.preprocessing.pipeline import build_clean_student_dataset, split_stratified

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("run_preprocessing")


def main() -> None:
    raw_dir = PROJECT_ROOT / "data" / "raw"
    processed_dir = PROJECT_ROOT / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    download_kaggle_dataset(raw_dir=raw_dir)
    raw_df = load_raw_dataset(raw_dir=raw_dir)
    clean_df = build_clean_student_dataset(raw_df)

    output_csv = processed_dir / "student_dropout_clean.csv"
    clean_df.to_csv(output_csv, index=False)

    splits = split_stratified(clean_df, test_size=0.2, val_size=0.1, random_state=42)
    summary = {
        "total_records": len(clean_df),
        "total_columns": int(clean_df.shape[1]),
        "target_distribution": {
            "dropped_out_1": int((clean_df["target"] == 1).sum()),
            "retained_0": int((clean_df["target"] == 0).sum()),
        },
        "splits": {
            "train_rows": len(splits.train),
            "val_rows": len(splits.val),
            "test_rows": len(splits.test),
        },
        "output_csv": str(output_csv.relative_to(PROJECT_ROOT).as_posix()),
    }
    (processed_dir / "preprocessing_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    logger.info("Saved clean dataset to %s (%d rows, %d cols)", output_csv, len(clean_df), clean_df.shape[1])


if __name__ == "__main__":
    main()
