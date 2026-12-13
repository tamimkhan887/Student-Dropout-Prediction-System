from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.preprocessing.validation import (
    ENROLLMENT_KEY,
    REQUIRED_COLUMNS,
    validate_raw_tables,
    validate_student_course_records,
)

logger = logging.getLogger(__name__)

OUTCOME_MAPPING: dict[str, int] = {
    "Withdrawn": 1,
    "Pass": 0,
    "Fail": 0,
    "Distinction": 0,
}

CATEGORICAL_FEATURES: list[str] = [
    "code_module",
    "code_presentation",
    "gender",
    "region",
    "highest_education",
    "imd_band",
    "age_band",
    "disability",
]

NUMERIC_FEATURES: list[str] = [
    "num_of_prev_attempts",
    "studied_credits",
    "date_registration",
    "module_presentation_length",
    "total_clicks_cutoff",
    "active_days_cutoff",
    "unique_sites_cutoff",
    "mean_clicks_per_active_day",
    "assessments_submitted_cutoff",
    "mean_score_cutoff",
    "late_submissions_cutoff",
    "has_assessment_cutoff",
]


@dataclass(frozen=True)
class DatasetSplits:
    """Container for student-grouped train, validation, and test DataFrames."""

    train: pd.DataFrame
    val: pd.DataFrame
    test: pd.DataFrame


def load_clean_oulad_tables(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Load all 7 raw OULAD CSVs with '?' parsed as NaN and basic normalization."""
    tables: dict[str, pd.DataFrame] = {}
    for table_name in REQUIRED_COLUMNS:
        csv_path = raw_dir / f"{table_name}.csv"
        if not csv_path.exists():
            raise FileNotFoundError(f"Required OULAD file not found: {csv_path}")
        tables[table_name] = pd.read_csv(csv_path, na_values=["?"])

    validate_raw_tables(tables)

    # Normalize inconsistent imd_band label ('10-20' -> '10-20%')
    if "imd_band" in tables["studentInfo"].columns:
        tables["studentInfo"]["imd_band"] = tables["studentInfo"]["imd_band"].replace(
            {"10-20": "10-20%"}
        )

    # Deduplicate exact duplicate rows in studentVle
    raw_vle_rows = len(tables["studentVle"])
    tables["studentVle"] = tables["studentVle"].drop_duplicates().reset_index(drop=True)
    removed_dups = raw_vle_rows - len(tables["studentVle"])
    logger.info(
        "Deduplicated studentVle: removed %d exact duplicate rows (%d remaining)",
        removed_dups,
        len(tables["studentVle"]),
    )

    return tables


def map_final_result_to_binary(final_result: pd.Series) -> pd.Series:
    """Map OULAD final_result to binary target (Withdrawn=1, others=0)."""
    unknown = set(final_result.dropna().unique()) - set(OUTCOME_MAPPING.keys())
    if unknown:
        raise ValueError(f"Unexpected final_result categories: {unknown}")
    return final_result.map(OUTCOME_MAPPING).astype(int)


def build_student_course_dataset(
    tables: dict[str, pd.DataFrame],
    cutoff_day: int = 60,
) -> pd.DataFrame:
    """Construct one leakage-free record per (code_module, code_presentation, id_student).

    Only VLE interactions with date <= cutoff_day and assessments with both
    due date <= cutoff_day and date_submitted <= cutoff_day are included.
    """
    validate_raw_tables(tables)

    student_info = tables["studentInfo"].copy()
    student_reg = tables["studentRegistration"][
        [*ENROLLMENT_KEY, "date_registration"]
    ].copy()
    courses = tables["courses"][
        ["code_module", "code_presentation", "module_presentation_length"]
    ].copy()

    # Base student-course table (1:1 join verified)
    base = student_info.merge(student_reg, on=ENROLLMENT_KEY, how="left", validate="one_to_one")
    base = base.merge(
        courses,
        on=["code_module", "code_presentation"],
        how="left",
        validate="many_to_one",
    )

    # Target mapping & strict removal of leakage columns
    base["target"] = map_final_result_to_binary(base["final_result"])
    base = base.drop(columns=["final_result"])

    # Temporal VLE aggregation (date <= cutoff_day)
    vle_filtered = tables["studentVle"].loc[tables["studentVle"]["date"] <= cutoff_day]
    if vle_filtered.empty:
        vle_agg = pd.DataFrame(
            columns=[
                *ENROLLMENT_KEY,
                "total_clicks_cutoff",
                "active_days_cutoff",
                "unique_sites_cutoff",
            ]
        )
    else:
        vle_agg = (
            vle_filtered.groupby(ENROLLMENT_KEY, as_index=False)
            .agg(
                total_clicks_cutoff=("sum_click", "sum"),
                active_days_cutoff=("date", "nunique"),
                unique_sites_cutoff=("id_site", "nunique"),
            )
        )

    base = base.merge(vle_agg, on=ENROLLMENT_KEY, how="left", validate="one_to_one")
    for col in ("total_clicks_cutoff", "active_days_cutoff", "unique_sites_cutoff"):
        base[col] = base[col].fillna(0).astype(int)

    base["mean_clicks_per_active_day"] = np.where(
        base["active_days_cutoff"] > 0,
        base["total_clicks_cutoff"] / base["active_days_cutoff"],
        0.0,
    )

    # Temporal assessment aggregation (due date <= cutoff_day & date_submitted <= cutoff_day)
    assessments = tables["assessments"][
        ["id_assessment", "code_module", "code_presentation", "date"]
    ].rename(columns={"date": "due_date"})
    sa = tables["studentAssessment"].merge(
        assessments, on="id_assessment", how="left", validate="many_to_one"
    )
    sa_filtered = sa.loc[
        (sa["date_submitted"] <= cutoff_day)
        & (sa["due_date"].notna())
        & (sa["due_date"] <= cutoff_day)
    ].copy()

    if sa_filtered.empty:
        assess_agg = pd.DataFrame(
            columns=[
                *ENROLLMENT_KEY,
                "assessments_submitted_cutoff",
                "mean_score_cutoff",
                "late_submissions_cutoff",
            ]
        )
    else:
        sa_filtered["is_late"] = (sa_filtered["date_submitted"] > sa_filtered["due_date"]).astype(
            int
        )
        assess_agg = (
            sa_filtered.groupby(ENROLLMENT_KEY, as_index=False)
            .agg(
                assessments_submitted_cutoff=("id_assessment", "nunique"),
                mean_score_cutoff=("score", "mean"),
                late_submissions_cutoff=("is_late", "sum"),
            )
        )

    base = base.merge(assess_agg, on=ENROLLMENT_KEY, how="left", validate="one_to_one")
    base["assessments_submitted_cutoff"] = (
        base["assessments_submitted_cutoff"].fillna(0).astype(int)
    )
    base["late_submissions_cutoff"] = base["late_submissions_cutoff"].fillna(0).astype(int)
    base["has_assessment_cutoff"] = (base["assessments_submitted_cutoff"] > 0).astype(int)
    base["mean_score_cutoff"] = base["mean_score_cutoff"].fillna(0.0).astype(float)

    validate_student_course_records(base)
    return base


def split_student_grouped(
    df: pd.DataFrame,
    test_size: float = 0.2,
    val_size: float = 0.1,
    random_state: int = 42,
) -> DatasetSplits:
    """Split dataset into train, val, and test grouped by id_student to prevent leakage."""
    gss_test = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    train_val_idx, test_idx = next(gss_test.split(df, df["target"], groups=df["id_student"]))

    train_val_df = df.iloc[train_val_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)

    relative_val_size = val_size / (1.0 - test_size)
    gss_val = GroupShuffleSplit(
        n_splits=1, test_size=relative_val_size, random_state=random_state
    )
    train_idx, val_idx = next(
        gss_val.split(train_val_df, train_val_df["target"], groups=train_val_df["id_student"])
    )

    train_df = train_val_df.iloc[train_idx].reset_index(drop=True)
    val_df = train_val_df.iloc[val_idx].reset_index(drop=True)

    return DatasetSplits(train=train_df, val=val_df, test=test_df)


def build_preprocessor(
    numeric_features: list[str] = NUMERIC_FEATURES,
    categorical_features: list[str] = CATEGORICAL_FEATURES,
) -> ColumnTransformer:
    """Create an unfitted ColumnTransformer for numeric and categorical features.

    Must be fit on training data only.
    """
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
