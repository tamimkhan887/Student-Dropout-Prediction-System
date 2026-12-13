from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.preprocessing.pipeline import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    build_preprocessor,
    build_student_course_dataset,
    load_clean_oulad_tables,
    split_student_grouped,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("run_preprocessing")


def main() -> None:
    raw_dir = PROJECT_ROOT / "data" / "raw"
    processed_dir = PROJECT_ROOT / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    cutoff_day = 60
    tables = load_clean_oulad_tables(raw_dir=raw_dir)
    dataset = build_student_course_dataset(tables=tables, cutoff_day=cutoff_day)

    output_csv = processed_dir / f"student_course_cutoff_{cutoff_day}.csv"
    dataset.to_csv(output_csv, index=False)

    splits = split_student_grouped(dataset, test_size=0.2, val_size=0.1, random_state=42)
    feature_cols = [*NUMERIC_FEATURES, *CATEGORICAL_FEATURES]
    preprocessor = build_preprocessor()
    x_train_t = preprocessor.fit_transform(splits.train[feature_cols])
    x_val_t = preprocessor.transform(splits.val[feature_cols])
    x_test_t = preprocessor.transform(splits.test[feature_cols])

    summary = {
        "cutoff_day": cutoff_day,
        "total_records": int(len(dataset)),
        "total_columns": int(dataset.shape[1]),
        "target_distribution": {
            "withdrawn_1": int((dataset["target"] == 1).sum()),
            "non_withdrawn_0": int((dataset["target"] == 0).sum()),
        },
        "splits": {
            "train_rows": int(len(splits.train)),
            "val_rows": int(len(splits.val)),
            "test_rows": int(len(splits.test)),
            "transformed_feature_dim": int(x_train_t.shape[1]),
            "val_shape": list(x_val_t.shape),
            "test_shape": list(x_test_t.shape),
        },
        "output_csv": str(output_csv.relative_to(PROJECT_ROOT).as_posix()),
    }

    summary_path = processed_dir / "preprocessing_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    logger.info("Saved clean intermediate dataset to %s (%d rows)", output_csv, len(dataset))
    logger.info("Train/Val/Test rows: %d / %d / %d", len(splits.train), len(splits.val), len(splits.test))
    logger.info("Transformed feature count: %d", x_train_t.shape[1])


if __name__ == "__main__":
    main()
