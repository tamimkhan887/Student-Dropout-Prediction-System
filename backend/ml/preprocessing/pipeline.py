from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import StratifiedShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.preprocessing.validation import (
    LEAKAGE_COLUMNS,
    validate_processed_records,
    validate_raw_dataset,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DatasetSplits:
    """Container for stratified train, validation, and test DataFrames."""

    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame


def map_dropped_out_to_binary(series: pd.Series) -> pd.Series:
    """Map Dropped_Out (True/False) to binary target (1/0)."""
    mapping = {
        True: 1,
        False: 0,
        "True": 1,
        "False": 0,
        "true": 1,
        "false": 0,
        1: 1,
        0: 0,
    }
    mapped = series.map(mapping)
    if mapped.isna().any():
        unknown = series[mapped.isna()].unique().tolist()
        raise ValueError(f"Unexpected Dropped_Out values: {unknown}")
    return mapped.astype(int)


def build_clean_student_dataset(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Validate raw Kaggle dataset, deduplicate, map target, and drop leakage columns."""
    validate_raw_dataset(raw_df)
    df = raw_df.drop_duplicates().reset_index(drop=True).copy()

    if "id_student" not in df.columns:
        df.insert(0, "id_student", range(1, len(df) + 1))

    df["target"] = map_dropped_out_to_binary(df["Dropped_Out"])
    drop_cols = [c for c in LEAKAGE_COLUMNS if c in df.columns]
    df = df.drop(columns=drop_cols)

    validate_processed_records(df)
    return df


def split_stratified(
    df: pd.DataFrame,
    test_size: float = 0.2,
    val_size: float = 0.1,
    random_state: int = 42,
) -> DatasetSplits:
    """Split dataset into stratified train, val, and test partitions."""
    sss_test = StratifiedShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    train_val_idx, test_idx = next(sss_test.split(df, df["target"]))
    train_val_df = df.iloc[train_val_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)

    rel_val_size = val_size / (1.0 - test_size)
    sss_val = StratifiedShuffleSplit(
        n_splits=1, test_size=rel_val_size, random_state=random_state
    )
    train_idx, val_idx = next(sss_val.split(train_val_df, train_val_df["target"]))
    train_df = train_val_df.iloc[train_idx].reset_index(drop=True)
    val_df = train_val_df.iloc[val_idx].reset_index(drop=True)

    return DatasetSplits(train=train_df, val=val_df, test=test_df)


def build_preprocessor(
    numeric_features: list[str],
    categorical_features: list[str],
) -> ColumnTransformer:
    """Create an unfitted ColumnTransformer (fit on training data only)."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="Missing")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_features),
            ("cat", categorical_transformer, categorical_features),
        ],
        remainder="drop",
    )
