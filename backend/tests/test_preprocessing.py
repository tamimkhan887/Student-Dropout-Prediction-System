import numpy as np
import pandas as pd
import pytest

from ml.preprocessing.pipeline import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    build_preprocessor,
    build_student_course_dataset,
    map_final_result_to_binary,
    split_student_grouped,
)
from ml.preprocessing.validation import (
    validate_raw_tables,
    validate_student_course_records,
)


def _make_synthetic_tables() -> dict[str, pd.DataFrame]:
    return {
        "courses": pd.DataFrame(
            {
                "code_module": ["AAA", "AAA"],
                "code_presentation": ["2014J", "2014B"],
                "module_presentation_length": [268, 240],
            }
        ),
        "assessments": pd.DataFrame(
            {
                "code_module": ["AAA", "AAA"],
                "code_presentation": ["2014J", "2014J"],
                "id_assessment": [10, 11],
                "assessment_type": ["TMA", "TMA"],
                "date": [30.0, 120.0],  # 11 is after cutoff_day=60
                "weight": [20.0, 30.0],
            }
        ),
        "vle": pd.DataFrame(
            {
                "id_site": [100, 101],
                "code_module": ["AAA", "AAA"],
                "code_presentation": ["2014J", "2014J"],
                "activity_type": ["resource", "forumng"],
                "week_from": [np.nan, np.nan],
                "week_to": [np.nan, np.nan],
            }
        ),
        "studentInfo": pd.DataFrame(
            {
                "code_module": ["AAA", "AAA", "AAA", "AAA", "AAA"],
                "code_presentation": ["2014J", "2014B", "2014J", "2014J", "2014J"],
                "id_student": [1, 1, 2, 3, 4],  # student 1 appears twice
                "gender": ["M", "M", "F", "F", "M"],
                "region": ["Scotland", "Scotland", "Wales", "London Region", "North Region"],
                "highest_education": [
                    "A Level or Equivalent",
                    "A Level or Equivalent",
                    "HE Qualification",
                    "Lower Than A Level",
                    "A Level or Equivalent",
                ],
                "imd_band": ["10-20%", "10-20%", np.nan, "30-40%", "50-60%"],
                "age_band": ["0-35", "0-35", "35-55", "0-35", "0-35"],
                "num_of_prev_attempts": [0, 0, 1, 0, 0],
                "studied_credits": [60, 60, 120, 60, 90],
                "disability": ["N", "N", "Y", "N", "N"],
                "final_result": ["Withdrawn", "Pass", "Fail", "Distinction", "Pass"],
            }
        ),
        "studentRegistration": pd.DataFrame(
            {
                "code_module": ["AAA", "AAA", "AAA", "AAA", "AAA"],
                "code_presentation": ["2014J", "2014B", "2014J", "2014J", "2014J"],
                "id_student": [1, 1, 2, 3, 4],
                "date_registration": [-30.0, -20.0, -10.0, np.nan, -15.0],
                "date_unregistration": [25.0, np.nan, np.nan, np.nan, np.nan],
            }
        ),
        "studentAssessment": pd.DataFrame(
            {
                "id_assessment": [10, 11, 10],
                "id_student": [1, 1, 2],
                "date_submitted": [28, 115, 70],  # student 1 assessment 11 & student 2 > 60
                "is_banked": [0, 0, 0],
                "score": [75.0, 90.0, 50.0],
            }
        ),
        "studentVle": pd.DataFrame(
            {
                "code_module": ["AAA", "AAA", "AAA"],
                "code_presentation": ["2014J", "2014J", "2014J"],
                "id_student": [1, 1, 2],
                "id_site": [100, 101, 100],
                "date": [10, 90, 60],  # day 90 must be excluded at cutoff_day=60
                "sum_click": [5, 100, 12],
            }
        ),
    }


def test_validate_raw_tables_raises_on_missing_table_or_column() -> None:
    tables = _make_synthetic_tables()
    incomplete = {k: v for k, v in tables.items() if k != "courses"}
    with pytest.raises(ValueError, match="Missing required OULAD tables"):
        validate_raw_tables(incomplete)

    tables["courses"] = tables["courses"].drop(columns=["module_presentation_length"])
    with pytest.raises(ValueError, match="missing required columns"):
        validate_raw_tables(tables)


def test_map_final_result_to_binary() -> None:
    series = pd.Series(["Withdrawn", "Pass", "Fail", "Distinction"])
    mapped = map_final_result_to_binary(series)
    assert mapped.tolist() == [1, 0, 0, 0]

    with pytest.raises(ValueError, match="Unexpected final_result"):
        map_final_result_to_binary(pd.Series(["Unknown"]))


def test_build_student_course_dataset_enforces_temporal_cutoff_and_no_leakage() -> None:
    tables = _make_synthetic_tables()
    df = build_student_course_dataset(tables, cutoff_day=60)

    assert len(df) == 5
    assert "final_result" not in df.columns
    assert "date_unregistration" not in df.columns

    s1_j = df[(df["id_student"] == 1) & (df["code_presentation"] == "2014J")].iloc[0]
    assert s1_j["target"] == 1
    assert s1_j["total_clicks_cutoff"] == 5  # day 90 (100 clicks) excluded
    assert s1_j["assessments_submitted_cutoff"] == 1  # assessment 11 (day 115) excluded
    assert s1_j["mean_score_cutoff"] == 75.0

    s2 = df[df["id_student"] == 2].iloc[0]
    assert s2["target"] == 0
    assert s2["total_clicks_cutoff"] == 12  # day 60 is included (<= cutoff)
    assert s2["assessments_submitted_cutoff"] == 0  # submitted day 70 > 60 excluded


def test_validate_student_course_records_rejects_leakage_or_duplicates() -> None:
    tables = _make_synthetic_tables()
    df = build_student_course_dataset(tables, cutoff_day=60)

    df_with_leak = df.copy()
    df_with_leak["date_unregistration"] = 10.0
    with pytest.raises(ValueError, match="target leakage"):
        validate_student_course_records(df_with_leak)

    df_dup = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="Duplicate student-course records"):
        validate_student_course_records(df_dup)


def test_student_grouped_split_and_train_only_preprocessor() -> None:
    tables = _make_synthetic_tables()
    df = build_student_course_dataset(tables, cutoff_day=60)

    splits = split_student_grouped(df, test_size=0.25, val_size=0.25, random_state=42)
    train_ids = set(splits.train["id_student"])
    val_ids = set(splits.val["id_student"])
    test_ids = set(splits.test["id_student"])

    assert train_ids.isdisjoint(val_ids)
    assert train_ids.isdisjoint(test_ids)
    assert val_ids.isdisjoint(test_ids)

    feature_cols = [*NUMERIC_FEATURES, *CATEGORICAL_FEATURES]
    preprocessor = build_preprocessor()
    x_train = preprocessor.fit_transform(splits.train[feature_cols])
    x_val = preprocessor.transform(splits.val[feature_cols])
    x_test = preprocessor.transform(splits.test[feature_cols])

    assert x_train.shape[1] == x_val.shape[1] == x_test.shape[1]
    assert not np.isnan(x_train).any()
    assert not np.isnan(x_val).any()
    assert not np.isnan(x_test).any()
