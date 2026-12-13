from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from ml.preprocessing.pipeline import map_final_result_to_binary
from ml.preprocessing.validation import (
    ENROLLMENT_KEY,
    validate_raw_tables,
    validate_student_course_records,
)

logger = logging.getLogger(__name__)

SENSITIVE_OR_PROXY_COLUMNS: tuple[str, ...] = (
    "gender",
    "disability",
    "region",
    "imd_band",
)

CORE_VLE_ACTIVITY_CATEGORIES: tuple[str, ...] = (
    "resource",
    "oucontent",
    "forumng",
    "quiz",
    "subpage",
    "url",
    "homepage",
    "oucollaborate",
)


def engineer_registration_and_course_features(
    student_info: pd.DataFrame,
    student_registration: pd.DataFrame,
    courses: pd.DataFrame,
    include_sensitive_features: bool = False,
) -> pd.DataFrame:
    """Build student-course base with registration timing, course, and academic context."""
    reg_cols = [*ENROLLMENT_KEY, "date_registration"]
    base = student_info.merge(
        student_registration[reg_cols],
        on=ENROLLMENT_KEY,
        how="left",
        validate="one_to_one",
    )
    base = base.merge(
        courses[["code_module", "code_presentation", "module_presentation_length"]],
        on=["code_module", "code_presentation"],
        how="left",
        validate="many_to_one",
    )

    base["target"] = map_final_result_to_binary(base["final_result"])
    base = base.drop(columns=["final_result"])

    # Registration timing features
    base["has_registration_date"] = base["date_registration"].notna().astype(int)
    base["is_late_registration"] = (base["date_registration"].fillna(0) > 0).astype(int)
    base["days_registered_before_start"] = np.where(
        base["date_registration"].notna(),
        np.maximum(0.0, -base["date_registration"]),
        np.nan,
    )

    # Course presentation & prior academic features
    base["presentation_semester"] = base["code_presentation"].str[-1]
    base["is_repeat_attempt"] = (base["num_of_prev_attempts"] > 0).astype(int)

    if not include_sensitive_features:
        drop_cols = [c for c in SENSITIVE_OR_PROXY_COLUMNS if c in base.columns]
        if drop_cols:
            base = base.drop(columns=drop_cols)

    return base


def engineer_assessment_features(
    base_keys: pd.DataFrame,
    assessments: pd.DataFrame,
    student_assessment: pd.DataFrame,
    cutoff_day: int = 60,
) -> pd.DataFrame:
    """Aggregate assessment timing, scores, and completion features up to cutoff_day."""
    eligible_assessments = assessments.loc[
        assessments["date"].notna() & (assessments["date"] <= cutoff_day),
        ["id_assessment", "code_module", "code_presentation", "date", "weight"],
    ].rename(columns={"date": "due_date"})

    eligible_counts = (
        eligible_assessments.groupby(["code_module", "code_presentation"], as_index=False)
        .agg(eligible_assessments_count=("id_assessment", "nunique"))
    )

    sa = student_assessment.merge(
        eligible_assessments,
        on="id_assessment",
        how="inner",
        validate="many_to_one",
    )
    sa = sa.loc[sa["date_submitted"] <= cutoff_day].copy()

    result = base_keys[ENROLLMENT_KEY].merge(
        eligible_counts,
        on=["code_module", "code_presentation"],
        how="left",
        validate="many_to_one",
    )
    result["eligible_assessments_count"] = (
        result["eligible_assessments_count"].fillna(0).astype(int)
    )

    if sa.empty:
        agg_df = pd.DataFrame(columns=ENROLLMENT_KEY)
    else:
        sa["submission_delay"] = sa["date_submitted"] - sa["due_date"]
        sa["is_late"] = (sa["submission_delay"] > 0).astype(int)
        sa["weighted_score"] = sa["score"].fillna(0.0) * sa["weight"].fillna(0.0)

        agg_df = sa.groupby(ENROLLMENT_KEY, as_index=False).agg(
            assessments_submitted_count=("id_assessment", "nunique"),
            banked_assessments_count=("is_banked", "sum"),
            mean_score=("score", "mean"),
            min_score=("score", "min"),
            max_score=("score", "max"),
            score_std=("score", "std"),
            weighted_score_sum=("weighted_score", "sum"),
            weight_sum=("weight", "sum"),
            mean_submission_delay=("submission_delay", "mean"),
            late_submissions_count=("is_late", "sum"),
            earliest_submission_day=("date_submitted", "min"),
            latest_submission_day=("date_submitted", "max"),
        )
        agg_df["weighted_mean_score"] = np.where(
            agg_df["weight_sum"] > 0,
            agg_df["weighted_score_sum"] / agg_df["weight_sum"],
            agg_df["mean_score"],
        )
        agg_df = agg_df.drop(columns=["weighted_score_sum", "weight_sum"])

    result = result.merge(agg_df, on=ENROLLMENT_KEY, how="left", validate="one_to_one")

    count_cols = [
        "assessments_submitted_count",
        "banked_assessments_count",
        "late_submissions_count",
    ]
    for col in count_cols:
        if col not in result.columns:
            result[col] = 0
        result[col] = result[col].fillna(0).astype(int)

    score_and_timing_cols = [
        "mean_score",
        "min_score",
        "max_score",
        "score_std",
        "weighted_mean_score",
        "mean_submission_delay",
        "earliest_submission_day",
        "latest_submission_day",
    ]
    for col in score_and_timing_cols:
        if col not in result.columns:
            result[col] = 0.0
        result[col] = result[col].fillna(0.0).astype(float)

    result["has_any_assessment"] = (result["assessments_submitted_count"] > 0).astype(int)
    result["assessment_completion_rate"] = np.where(
        result["eligible_assessments_count"] > 0,
        result["assessments_submitted_count"] / result["eligible_assessments_count"],
        0.0,
    )
    result["late_submission_ratio"] = np.where(
        result["assessments_submitted_count"] > 0,
        result["late_submissions_count"] / result["assessments_submitted_count"],
        0.0,
    )

    return result


def engineer_vle_features(
    base_keys: pd.DataFrame,
    vle: pd.DataFrame,
    student_vle: pd.DataFrame,
    cutoff_day: int = 60,
) -> pd.DataFrame:
    """Aggregate VLE interaction volume, frequency, temporal dynamics, and material categories."""
    svle = student_vle.loc[student_vle["date"] <= cutoff_day].copy()
    result = base_keys[ENROLLMENT_KEY].copy()

    if svle.empty:
        svle_agg = pd.DataFrame(columns=ENROLLMENT_KEY)
    else:
        midpoint = cutoff_day // 2
        svle["is_pre_start"] = svle["date"] < 0
        svle["is_early_window"] = (svle["date"] >= 0) & (svle["date"] <= midpoint)
        svle["is_recent_window"] = (svle["date"] > midpoint) & (svle["date"] <= cutoff_day)

        svle["pre_start_clicks"] = np.where(svle["is_pre_start"], svle["sum_click"], 0)
        svle["early_window_clicks"] = np.where(svle["is_early_window"], svle["sum_click"], 0)
        svle["recent_window_clicks"] = np.where(svle["is_recent_window"], svle["sum_click"], 0)

        # Daily totals per student-course for max_daily_clicks
        daily_clicks = (
            svle.groupby([*ENROLLMENT_KEY, "date"], as_index=False)["sum_click"]
            .sum()
            .groupby(ENROLLMENT_KEY, as_index=False)["sum_click"]
            .max()
            .rename(columns={"sum_click": "max_daily_clicks"})
        )

        svle_agg = svle.groupby(ENROLLMENT_KEY, as_index=False).agg(
            total_clicks=("sum_click", "sum"),
            active_days=("date", "nunique"),
            unique_sites_accessed=("id_site", "nunique"),
            pre_start_clicks=("pre_start_clicks", "sum"),
            early_window_clicks=("early_window_clicks", "sum"),
            recent_window_clicks=("recent_window_clicks", "sum"),
            first_active_day=("date", "min"),
            last_active_day=("date", "max"),
        )
        svle_agg = svle_agg.merge(daily_clicks, on=ENROLLMENT_KEY, how="left", validate="one_to_one")

    result = result.merge(svle_agg, on=ENROLLMENT_KEY, how="left", validate="one_to_one")

    zero_int_cols = [
        "total_clicks",
        "active_days",
        "unique_sites_accessed",
        "pre_start_clicks",
        "early_window_clicks",
        "recent_window_clicks",
        "max_daily_clicks",
    ]
    for col in zero_int_cols:
        if col not in result.columns:
            result[col] = 0
        result[col] = result[col].fillna(0).astype(int)

    for day_col in ("first_active_day", "last_active_day"):
        if day_col not in result.columns:
            result[day_col] = np.nan

    result["has_vle_activity"] = (result["total_clicks"] > 0).astype(int)
    result["log1p_total_clicks"] = np.log1p(result["total_clicks"])
    result["activity_rate"] = result["active_days"] / float(max(cutoff_day + 1, 1))
    result["mean_clicks_per_active_day"] = np.where(
        result["active_days"] > 0,
        result["total_clicks"] / result["active_days"],
        0.0,
    )
    result["engagement_trend_ratio"] = (result["recent_window_clicks"] + 1.0) / (
        result["early_window_clicks"] + 1.0
    )
    result["days_since_last_activity"] = np.where(
        result["last_active_day"].notna(),
        cutoff_day - result["last_active_day"],
        float(cutoff_day + 1),
    )
    result["first_active_day"] = result["first_active_day"].fillna(float(cutoff_day + 1))
    result["last_active_day"] = result["last_active_day"].fillna(-999.0)

    # Activity by learning material category (join studentVle with vle.activity_type)
    if svle.empty:
        cat_pivot = pd.DataFrame(columns=ENROLLMENT_KEY)
        unique_types = pd.DataFrame(columns=[*ENROLLMENT_KEY, "unique_activity_types"])
    else:
        svle_cat = svle.merge(
            vle[["id_site", "activity_type"]],
            on="id_site",
            how="left",
            validate="many_to_one",
        )
        svle_cat["material_group"] = np.where(
            svle_cat["activity_type"].isin(CORE_VLE_ACTIVITY_CATEGORIES),
            svle_cat["activity_type"],
            "other",
        )
        cat_pivot = (
            svle_cat.pivot_table(
                index=ENROLLMENT_KEY,
                columns="material_group",
                values="sum_click",
                aggfunc="sum",
                fill_value=0,
            )
            .reset_index()
        )
        cat_pivot.columns = [
            f"clicks_{c}" if c not in ENROLLMENT_KEY else c for c in cat_pivot.columns
        ]
        unique_types = (
            svle_cat.groupby(ENROLLMENT_KEY, as_index=False)["activity_type"]
            .nunique()
            .rename(columns={"activity_type": "unique_activity_types"})
        )

    result = result.merge(cat_pivot, on=ENROLLMENT_KEY, how="left", validate="one_to_one")
    result = result.merge(unique_types, on=ENROLLMENT_KEY, how="left", validate="one_to_one")

    expected_cat_cols = [f"clicks_{cat}" for cat in (*CORE_VLE_ACTIVITY_CATEGORIES, "other")]
    for col in [*expected_cat_cols, "unique_activity_types"]:
        if col not in result.columns:
            result[col] = 0
        result[col] = result[col].fillna(0).astype(int)

    return result


def build_feature_dataset(
    tables: dict[str, pd.DataFrame],
    cutoff_day: int = 60,
    include_sensitive_features: bool = False,
) -> pd.DataFrame:
    """Run the full student-course feature engineering pipeline."""
    validate_raw_tables(tables)

    base = engineer_registration_and_course_features(
        student_info=tables["studentInfo"],
        student_registration=tables["studentRegistration"],
        courses=tables["courses"],
        include_sensitive_features=include_sensitive_features,
    )
    assess_feats = engineer_assessment_features(
        base_keys=base,
        assessments=tables["assessments"],
        student_assessment=tables["studentAssessment"],
        cutoff_day=cutoff_day,
    )
    vle_feats = engineer_vle_features(
        base_keys=base,
        vle=tables["vle"],
        student_vle=tables["studentVle"],
        cutoff_day=cutoff_day,
    )

    features_df = base.merge(assess_feats, on=ENROLLMENT_KEY, how="inner", validate="one_to_one")
    features_df = features_df.merge(
        vle_feats, on=ENROLLMENT_KEY, how="inner", validate="one_to_one"
    )

    validate_student_course_records(features_df)
    logger.info(
        "Engineered feature dataset: %d rows, %d columns (cutoff_day=%d, include_sensitive=%s)",
        len(features_df),
        features_df.shape[1],
        cutoff_day,
        include_sensitive_features,
    )
    return features_df
