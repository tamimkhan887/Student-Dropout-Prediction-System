from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from ml.preprocessing.pipeline import build_clean_student_dataset
from ml.preprocessing.validation import validate_processed_records

logger = logging.getLogger(__name__)

SENSITIVE_OR_PROXY_COLUMNS: tuple[str, ...] = ("Gender",)


def add_engineered_features(
    df: pd.DataFrame,
    include_sensitive_features: bool = False,
) -> pd.DataFrame:
    """Add domain-justified early-warning features without target leakage.

    Works identically for offline training (with target) and live inference (without target).
    """
    out = df.copy()

    out["grade_mean_early"] = (out["Grade_1"] + out["Grade_2"]) / 2.0
    out["grade_trend"] = out["Grade_2"] - out["Grade_1"]
    out["is_failing_early"] = (out["grade_mean_early"] < 10.0).astype(int)
    out["has_prior_failures"] = (out["Number_of_Failures"] > 0).astype(int)
    out["high_absences"] = (out["Number_of_Absences"] >= 10).astype(int)
    out["parental_edu_avg"] = (out["Mother_Education"] + out["Father_Education"]) / 2.0
    out["total_alcohol_index"] = (
        out["Weekend_Alcohol_Consumption"] + out["Weekday_Alcohol_Consumption"]
    )
    out["support_count"] = (
        (out["School_Support"].astype(str).str.lower() == "yes").astype(int)
        + (out["Family_Support"].astype(str).str.lower() == "yes").astype(int)
        + (out["Extra_Paid_Class"].astype(str).str.lower() == "yes").astype(int)
    )
    out["engagement_balance"] = out["Study_Time"] - out["Going_Out"]
    out["log1p_absences"] = np.log1p(np.maximum(0, out["Number_of_Absences"]))

    if not include_sensitive_features:
        drop_cols = [c for c in SENSITIVE_OR_PROXY_COLUMNS if c in out.columns]
        if drop_cols:
            out = out.drop(columns=drop_cols)

    return out


def build_feature_dataset(
    raw_df: pd.DataFrame,
    include_sensitive_features: bool = False,
) -> pd.DataFrame:
    """Run full preprocessing and feature engineering on the Kaggle dropout dataset."""
    clean_df = build_clean_student_dataset(raw_df)
    features_df = add_engineered_features(
        clean_df, include_sensitive_features=include_sensitive_features
    )
    validate_processed_records(features_df)
    logger.info(
        "Engineered feature dataset: %d rows, %d columns (include_sensitive=%s)",
        len(features_df),
        features_df.shape[1],
        include_sensitive_features,
    )
    return features_df
