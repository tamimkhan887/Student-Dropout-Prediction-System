from pathlib import Path

import numpy as np
import pandas as pd

from ml.training.trainer import (
    create_group_splits,
    get_feature_columns,
    oversample_minority_in_training,
    run_training_experiments,
)


def _make_synthetic_engineered_df(n_students: int = 80) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    rows = []
    for sid in range(1, n_students + 1):
        # Give some students 2 courses to verify group splitting
        n_courses = 2 if sid % 4 == 0 else 1
        for c_idx in range(n_courses):
            clicks = int(rng.integers(0, 300))
            score = float(rng.uniform(30, 95))
            target = 1 if (clicks < 90 and score < 65) else 0
            rows.append(
                {
                    "code_module": "AAA" if c_idx == 0 else "BBB",
                    "code_presentation": "2014J",
                    "id_student": sid,
                    "presentation_semester": "J",
                    "highest_education": "A Level or Equivalent",
                    "age_band": "0-35",
                    "num_of_prev_attempts": 0,
                    "studied_credits": 60,
                    "date_registration": -20.0,
                    "module_presentation_length": 268,
                    "total_clicks": clicks,
                    "mean_score": score,
                    "target": target,
                }
            )
    return pd.DataFrame(rows)


def test_get_feature_columns_excludes_ids_and_target() -> None:
    df = _make_synthetic_engineered_df(20)
    num_cols, cat_cols = get_feature_columns(df)

    assert "id_student" not in num_cols and "id_student" not in cat_cols
    assert "target" not in num_cols and "target" not in cat_cols
    assert "total_clicks" in num_cols
    assert "code_module" in cat_cols


def test_create_group_splits_has_zero_student_overlap() -> None:
    df = _make_synthetic_engineered_df(60)
    splits = create_group_splits(df, test_size=0.2, val_size=0.1, random_state=42)

    train_ids = set(splits.train["id_student"])
    val_ids = set(splits.val["id_student"])
    test_ids = set(splits.test["id_student"])

    assert train_ids.isdisjoint(val_ids)
    assert train_ids.isdisjoint(test_ids)
    assert val_ids.isdisjoint(test_ids)


def test_oversample_minority_in_training_balances_classes() -> None:
    X = np.arange(20, dtype=float).reshape(10, 2)
    y = np.array([0, 0, 0, 0, 0, 0, 0, 1, 1, 1])

    X_res, y_res = oversample_minority_in_training(X, y, random_state=42)
    assert (y_res == 0).sum() == 7
    assert (y_res == 1).sum() == 7
    assert len(X_res) == 14


def test_run_training_experiments_saves_artifacts(tmp_path: Path) -> None:
    df = _make_synthetic_engineered_df(80)
    results = run_training_experiments(
        df=df,
        models_dir=tmp_path,
        cutoff_day=60,
        random_state=42,
    )

    assert set(results["model_comparison"].keys()) == {
        "logistic_regression",
        "random_forest",
        "xgboost",
    }
    assert (tmp_path / "dropout_model.joblib").exists()
    assert (tmp_path / "experiment_results.json").exists()
    assert (tmp_path / "model_config.json").exists()
