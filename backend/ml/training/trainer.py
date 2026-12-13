from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from ml.preprocessing.validation import LEAKAGE_COLUMNS

logger = logging.getLogger(__name__)

ID_COLUMNS: tuple[str, ...] = ("id_student",)
TARGET_COLUMN: str = "target"

CATEGORICAL_FEATURES: list[str] = [
    "code_module",
    "code_presentation",
    "presentation_semester",
    "highest_education",
    "age_band",
]


@dataclass(frozen=True)
class PartitionedData:
    """Student-grouped train, validation, and test partitions."""

    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame


def get_feature_columns(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Separate numeric and categorical feature columns, excluding IDs and target."""
    excluded = set(ID_COLUMNS) | {TARGET_COLUMN} | set(LEAKAGE_COLUMNS)
    cat_cols = [c for c in CATEGORICAL_FEATURES if c in df.columns]
    num_cols = [
        c for c in df.columns if c not in excluded and c not in cat_cols
    ]
    return num_cols, cat_cols


def load_engineered_dataset(csv_path: Path) -> pd.DataFrame:
    """Load the engineered feature dataset and verify absence of leakage columns."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Engineered dataset not found: {csv_path}")
    df = pd.read_csv(csv_path)
    for leak_col in LEAKAGE_COLUMNS:
        if leak_col in df.columns:
            raise ValueError(f"Leakage column '{leak_col}' found in dataset.")
    if TARGET_COLUMN not in df.columns:
        raise ValueError(f"Target column '{TARGET_COLUMN}' missing from dataset.")
    return df


def create_group_splits(
    df: pd.DataFrame,
    test_size: float = 0.2,
    val_size: float = 0.1,
    random_state: int = 42,
) -> PartitionedData:
    """Create student-grouped train/val/test partitions with zero student overlap."""
    gss_test = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    train_val_idx, test_idx = next(
        gss_test.split(df, df[TARGET_COLUMN], groups=df["id_student"])
    )
    train_val_df = df.iloc[train_val_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)

    rel_val_size = val_size / (1.0 - test_size)
    gss_val = GroupShuffleSplit(n_splits=1, test_size=rel_val_size, random_state=random_state)
    train_idx, val_idx = next(
        gss_val.split(
            train_val_df, train_val_df[TARGET_COLUMN], groups=train_val_df["id_student"]
        )
    )
    train_df = train_val_df.iloc[train_idx].reset_index(drop=True)
    val_df = train_val_df.iloc[val_idx].reset_index(drop=True)

    train_ids = set(train_df["id_student"])
    val_ids = set(val_df["id_student"])
    test_ids = set(test_df["id_student"])
    assert train_ids.isdisjoint(val_ids)
    assert train_ids.isdisjoint(test_ids)
    assert val_ids.isdisjoint(test_ids)

    return PartitionedData(train=train_df, val=val_df, test=test_df)


def build_feature_preprocessor(
    numeric_features: list[str],
    categorical_features: list[str],
) -> ColumnTransformer:
    """Create an unfitted ColumnTransformer (fit on training data only)."""
    numeric_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="Missing")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipe, numeric_features),
            ("cat", categorical_pipe, categorical_features),
        ],
        remainder="drop",
    )


def oversample_minority_in_training(
    X_train: np.ndarray,
    y_train: np.ndarray,
    random_state: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Randomly oversample minority class in training data only."""
    rng = np.random.default_rng(random_state)
    pos_idx = np.where(y_train == 1)[0]
    neg_idx = np.where(y_train == 0)[0]

    if len(pos_idx) == 0 or len(neg_idx) == 0 or len(pos_idx) >= len(neg_idx):
        return X_train, y_train

    sampled_pos_idx = rng.choice(pos_idx, size=len(neg_idx) - len(pos_idx), replace=True)
    combined_idx = np.concatenate([neg_idx, pos_idx, sampled_pos_idx])
    rng.shuffle(combined_idx)
    return X_train[combined_idx], y_train[combined_idx]


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
) -> dict[str, float]:
    """Compute binary classification metrics from ground-truth labels and probabilities."""
    y_pred = (y_prob >= threshold).astype(int)
    return {
        "roc_auc": float(roc_auc_score(y_true, y_prob)),
        "pr_auc": float(average_precision_score(y_true, y_prob)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "brier_score": float(brier_score_loss(y_true, y_prob)),
    }


def _fit_and_eval_candidate(
    estimator: Any,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    use_oversampling: bool = False,
    random_state: int = 42,
) -> tuple[Any, dict[str, float]]:
    if use_oversampling:
        X_fit, y_fit = oversample_minority_in_training(
            X_train, y_train, random_state=random_state
        )
    else:
        X_fit, y_fit = X_train, y_train

    estimator.fit(X_fit, y_fit)
    val_prob = estimator.predict_proba(X_val)[:, 1]
    val_metrics = compute_classification_metrics(y_val, val_prob)
    return estimator, val_metrics


def run_training_experiments(
    df: pd.DataFrame,
    models_dir: Path,
    cutoff_day: int = 60,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train, tune (on train/val only), compare, and persist LR, RF, and XGBoost."""
    models_dir.mkdir(parents=True, exist_ok=True)
    num_cols, cat_cols = get_feature_columns(df)
    feature_cols = [*num_cols, *cat_cols]

    splits = create_group_splits(df, test_size=0.2, val_size=0.1, random_state=random_state)
    preprocessor = build_feature_preprocessor(num_cols, cat_cols)

    # Fit preprocessing strictly on training data only
    X_train = preprocessor.fit_transform(splits.train[feature_cols])
    X_val = preprocessor.transform(splits.val[feature_cols])
    X_test = preprocessor.transform(splits.test[feature_cols])

    y_train = splits.train[TARGET_COLUMN].to_numpy(dtype=int)
    y_val = splits.val[TARGET_COLUMN].to_numpy(dtype=int)
    y_test = splits.test[TARGET_COLUMN].to_numpy(dtype=int)

    pos_count = int((y_train == 1).sum())
    neg_count = int((y_train == 0).sum())
    scale_pos_weight = float(neg_count / max(pos_count, 1))

    imbalance_info = {
        "train_total": int(len(y_train)),
        "train_withdrawn_1": pos_count,
        "train_non_withdrawn_0": neg_count,
        "train_positive_rate": round(pos_count / max(len(y_train), 1), 4),
        "imbalance_ratio_neg_to_pos": round(scale_pos_weight, 4),
    }

    trials: list[dict[str, Any]] = []
    best_per_family: dict[str, dict[str, Any]] = {}

    # 1. Logistic Regression (Baseline)
    lr_configs = [
        {"C": 0.1, "class_weight": None, "oversample": False},
        {"C": 1.0, "class_weight": None, "oversample": False},
        {"C": 10.0, "class_weight": None, "oversample": False},
        {"C": 1.0, "class_weight": "balanced", "oversample": False},
        {"C": 0.1, "class_weight": "balanced", "oversample": False},
        {"C": 1.0, "class_weight": None, "oversample": True},
    ]
    for cfg in lr_configs:
        est = LogisticRegression(
            C=cfg["C"],
            class_weight=cfg["class_weight"],
            max_iter=1000,
            random_state=random_state,
        )
        fitted, val_metrics = _fit_and_eval_candidate(
            est,
            X_train,
            y_train,
            X_val,
            y_val,
            use_oversampling=cfg["oversample"],
            random_state=random_state,
        )
        record = {
            "algorithm": "logistic_regression",
            "params": cfg,
            "val_metrics": val_metrics,
        }
        trials.append(record)
        if (
            "logistic_regression" not in best_per_family
            or val_metrics["roc_auc"]
            > best_per_family["logistic_regression"]["val_metrics"]["roc_auc"]
        ):
            best_per_family["logistic_regression"] = {**record, "estimator": fitted}

    # 2. Random Forest
    rf_configs = [
        {"n_estimators": 200, "max_depth": 10, "min_samples_leaf": 5, "class_weight": None, "oversample": False},
        {"n_estimators": 200, "max_depth": 15, "min_samples_leaf": 5, "class_weight": None, "oversample": False},
        {"n_estimators": 200, "max_depth": 15, "min_samples_leaf": 5, "class_weight": "balanced", "oversample": False},
        {"n_estimators": 300, "max_depth": 20, "min_samples_leaf": 3, "class_weight": "balanced_subsample", "oversample": False},
        {"n_estimators": 200, "max_depth": 15, "min_samples_leaf": 5, "class_weight": None, "oversample": True},
    ]
    for cfg in rf_configs:
        est = RandomForestClassifier(
            n_estimators=cfg["n_estimators"],
            max_depth=cfg["max_depth"],
            min_samples_leaf=cfg["min_samples_leaf"],
            class_weight=cfg["class_weight"],
            n_jobs=-1,
            random_state=random_state,
        )
        fitted, val_metrics = _fit_and_eval_candidate(
            est,
            X_train,
            y_train,
            X_val,
            y_val,
            use_oversampling=cfg["oversample"],
            random_state=random_state,
        )
        record = {
            "algorithm": "random_forest",
            "params": cfg,
            "val_metrics": val_metrics,
        }
        trials.append(record)
        if (
            "random_forest" not in best_per_family
            or val_metrics["roc_auc"] > best_per_family["random_forest"]["val_metrics"]["roc_auc"]
        ):
            best_per_family["random_forest"] = {**record, "estimator": fitted}

    # 3. XGBoost Classifier
    xgb_configs = [
        {"n_estimators": 200, "max_depth": 4, "learning_rate": 0.05, "subsample": 0.8, "colsample_bytree": 0.8, "scale_pos_weight": 1.0, "oversample": False},
        {"n_estimators": 300, "max_depth": 5, "learning_rate": 0.05, "subsample": 0.8, "colsample_bytree": 0.8, "scale_pos_weight": 1.0, "oversample": False},
        {"n_estimators": 300, "max_depth": 6, "learning_rate": 0.05, "subsample": 0.8, "colsample_bytree": 0.8, "scale_pos_weight": scale_pos_weight, "oversample": False},
        {"n_estimators": 300, "max_depth": 5, "learning_rate": 0.03, "subsample": 0.85, "colsample_bytree": 0.85, "scale_pos_weight": 1.0, "oversample": True},
    ]
    for cfg in xgb_configs:
        est = XGBClassifier(
            n_estimators=cfg["n_estimators"],
            max_depth=cfg["max_depth"],
            learning_rate=cfg["learning_rate"],
            subsample=cfg["subsample"],
            colsample_bytree=cfg["colsample_bytree"],
            scale_pos_weight=cfg["scale_pos_weight"],
            eval_metric="logloss",
            n_jobs=-1,
            random_state=random_state,
        )
        fitted, val_metrics = _fit_and_eval_candidate(
            est,
            X_train,
            y_train,
            X_val,
            y_val,
            use_oversampling=cfg["oversample"],
            random_state=random_state,
        )
        record = {
            "algorithm": "xgboost",
            "params": cfg,
            "val_metrics": val_metrics,
        }
        trials.append(record)
        if (
            "xgboost" not in best_per_family
            or val_metrics["roc_auc"] > best_per_family["xgboost"]["val_metrics"]["roc_auc"]
        ):
            best_per_family["xgboost"] = {**record, "estimator": fitted}

    # Evaluate each family's validation-selected best model once on held-out test set
    comparison: dict[str, Any] = {}
    transformed_feature_names = list(preprocessor.get_feature_names_out())

    for algo_name, info in best_per_family.items():
        est = info["estimator"]
        test_prob = est.predict_proba(X_test)[:, 1]
        test_metrics = compute_classification_metrics(y_test, test_prob)

        full_pipeline = Pipeline(
            steps=[("preprocessor", preprocessor), ("classifier", est)]
        )
        artifact_path = models_dir / f"{algo_name}.joblib"
        joblib.dump(
            {
                "pipeline": full_pipeline,
                "algorithm": algo_name,
                "params": info["params"],
                "feature_columns": feature_cols,
                "numeric_features": num_cols,
                "categorical_features": cat_cols,
                "transformed_feature_names": transformed_feature_names,
                "cutoff_day": cutoff_day,
            },
            artifact_path,
        )

        comparison[algo_name] = {
            "best_params": info["params"],
            "val_metrics": info["val_metrics"],
            "test_metrics": test_metrics,
            "artifact_path": str(artifact_path.as_posix()),
        }

    # Select overall best model strictly by validation ROC-AUC
    best_algo = max(
        comparison.keys(),
        key=lambda k: comparison[k]["val_metrics"]["roc_auc"],
    )
    best_bundle = joblib.load(models_dir / f"{best_algo}.joblib")
    best_model_path = models_dir / "dropout_model.joblib"
    joblib.dump(best_bundle, best_model_path)

    experiment_results = {
        "cutoff_day": cutoff_day,
        "random_state": random_state,
        "splits": {
            "train_rows": int(len(splits.train)),
            "val_rows": int(len(splits.val)),
            "test_rows": int(len(splits.test)),
        },
        "class_imbalance": imbalance_info,
        "num_raw_features": len(feature_cols),
        "num_transformed_features": len(transformed_feature_names),
        "selected_best_algorithm": best_algo,
        "selected_model_artifact": str(best_model_path.as_posix()),
        "model_comparison": comparison,
        "tuning_trials": trials,
    }

    (models_dir / "experiment_results.json").write_text(
        json.dumps(experiment_results, indent=2), encoding="utf-8"
    )
    (models_dir / "model_config.json").write_text(
        json.dumps(
            {
                "selected_best_algorithm": best_algo,
                "best_params": comparison[best_algo]["best_params"],
                "cutoff_day": cutoff_day,
                "numeric_features": num_cols,
                "categorical_features": cat_cols,
                "transformed_feature_names": transformed_feature_names,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    logger.info("Selected best model (by val ROC-AUC): %s", best_algo)
    return experiment_results
