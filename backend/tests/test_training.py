from pathlib import Path

import numpy as np

from ml.features.engineering import build_feature_dataset
from ml.training.trainer import (
    create_stratified_splits,
    get_feature_columns,
    oversample_minority_in_training,
    run_training_experiments,
)
from tests.test_preprocessing import make_synthetic_kaggle_df


def test_get_feature_columns_excludes_ids_and_target() -> None:
    df = build_feature_dataset(make_synthetic_kaggle_df(20))
    num_cols, cat_cols = get_feature_columns(df)

    assert "id_student" not in num_cols and "id_student" not in cat_cols
    assert "target" not in num_cols and "target" not in cat_cols
    assert "Grade_1" in num_cols
    assert "School" in cat_cols


def test_create_stratified_splits_has_zero_overlap() -> None:
    df = build_feature_dataset(make_synthetic_kaggle_df(60))
    splits = create_stratified_splits(df, test_size=0.2, val_size=0.1, random_state=42)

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


def test_run_training_experiments_saves_artifacts(tmp_path: Path) -> None:
    df = build_feature_dataset(make_synthetic_kaggle_df(80))
    results = run_training_experiments(df=df, models_dir=tmp_path, random_state=42)

    assert set(results["model_comparison"].keys()) == {
        "logistic_regression",
        "random_forest",
        "xgboost",
    }
    assert (tmp_path / "dropout_model.joblib").exists()
    assert (tmp_path / "experiment_results.json").exists()
    assert (tmp_path / "model_config.json").exists()
