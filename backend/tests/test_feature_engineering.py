import numpy as np
import pandas as pd

from ml.features.engineering import (
    SENSITIVE_OR_PROXY_COLUMNS,
    build_feature_dataset,
    engineer_assessment_features,
    engineer_registration_and_course_features,
    engineer_vle_features,
)


def _make_feature_test_tables() -> dict[str, pd.DataFrame]:
    return {
        "courses": pd.DataFrame(
            {
                "code_module": ["BBB"],
                "code_presentation": ["2014J"],
                "module_presentation_length": [268],
            }
        ),
        "assessments": pd.DataFrame(
            {
                "code_module": ["BBB", "BBB", "BBB"],
                "code_presentation": ["2014J", "2014J", "2014J"],
                "id_assessment": [1, 2, 3],
                "assessment_type": ["TMA", "CMA", "Exam"],
                "date": [20.0, 50.0, 200.0],  # id 3 > cutoff 60
                "weight": [25.0, 25.0, 100.0],
            }
        ),
        "vle": pd.DataFrame(
            {
                "id_site": [10, 11, 12],
                "code_module": ["BBB", "BBB", "BBB"],
                "code_presentation": ["2014J", "2014J", "2014J"],
                "activity_type": ["resource", "forumng", "glossary"],  # glossary -> other
                "week_from": [np.nan, np.nan, np.nan],
                "week_to": [np.nan, np.nan, np.nan],
            }
        ),
        "studentInfo": pd.DataFrame(
            {
                "code_module": ["BBB", "BBB"],
                "code_presentation": ["2014J", "2014J"],
                "id_student": [1001, 1002],
                "gender": ["F", "M"],
                "region": ["Scotland", "Wales"],
                "highest_education": ["A Level or Equivalent", "HE Qualification"],
                "imd_band": ["20-30%", "50-60%"],
                "age_band": ["0-35", "35-55"],
                "num_of_prev_attempts": [0, 2],
                "studied_credits": [60, 120],
                "disability": ["N", "Y"],
                "final_result": ["Pass", "Withdrawn"],
            }
        ),
        "studentRegistration": pd.DataFrame(
            {
                "code_module": ["BBB", "BBB"],
                "code_presentation": ["2014J", "2014J"],
                "id_student": [1001, 1002],
                "date_registration": [-25.0, 5.0],
                "date_unregistration": [np.nan, 40.0],
            }
        ),
        "studentAssessment": pd.DataFrame(
            {
                "id_assessment": [1, 2, 3, 1],
                "id_student": [1001, 1001, 1001, 1002],
                "date_submitted": [18, 55, 198, 22],  # 1001's id 2 is 5 days late; id 3 > 60
                "is_banked": [0, 0, 0, 0],
                "score": [80.0, 60.0, 95.0, 40.0],
            }
        ),
        "studentVle": pd.DataFrame(
            {
                "code_module": ["BBB", "BBB", "BBB", "BBB", "BBB"],
                "code_presentation": ["2014J", "2014J", "2014J", "2014J", "2014J"],
                "id_student": [1001, 1001, 1001, 1001, 1001],
                "id_site": [10, 11, 12, 10, 10],
                "date": [-5, 10, 45, 45, 90],  # day 90 excluded; 1002 has zero VLE activity
                "sum_click": [4, 6, 10, 5, 100],
            }
        ),
    }


def test_registration_and_sensitive_feature_filtering() -> None:
    tables = _make_feature_test_tables()
    base = engineer_registration_and_course_features(
        student_info=tables["studentInfo"],
        student_registration=tables["studentRegistration"],
        courses=tables["courses"],
        include_sensitive_features=False,
    )

    for col in SENSITIVE_OR_PROXY_COLUMNS:
        assert col not in base.columns

    s1 = base[base["id_student"] == 1001].iloc[0]
    s2 = base[base["id_student"] == 1002].iloc[0]
    assert s1["is_late_registration"] == 0
    assert s1["days_registered_before_start"] == 25.0
    assert s1["presentation_semester"] == "J"
    assert s1["is_repeat_attempt"] == 0

    assert s2["is_late_registration"] == 1
    assert s2["days_registered_before_start"] == 0.0
    assert s2["is_repeat_attempt"] == 1


def test_assessment_features_respect_cutoff_and_timing() -> None:
    tables = _make_feature_test_tables()
    base = tables["studentInfo"][["code_module", "code_presentation", "id_student"]]
    assess = engineer_assessment_features(
        base_keys=base,
        assessments=tables["assessments"],
        student_assessment=tables["studentAssessment"],
        cutoff_day=60,
    )

    s1 = assess[assess["id_student"] == 1001].iloc[0]
    assert s1["eligible_assessments_count"] == 2  # id 3 (day 200) excluded
    assert s1["assessments_submitted_count"] == 2
    assert s1["assessment_completion_rate"] == 1.0
    assert s1["mean_score"] == 70.0
    assert s1["late_submissions_count"] == 1
    assert s1["late_submission_ratio"] == 0.5
    assert s1["mean_submission_delay"] == 1.5  # (-2 + 5) / 2


def test_vle_features_respect_cutoff_categories_and_missing_activity() -> None:
    tables = _make_feature_test_tables()
    base = tables["studentInfo"][["code_module", "code_presentation", "id_student"]]
    vle_feats = engineer_vle_features(
        base_keys=base,
        vle=tables["vle"],
        student_vle=tables["studentVle"],
        cutoff_day=60,
    )

    s1 = vle_feats[vle_feats["id_student"] == 1001].iloc[0]
    assert s1["total_clicks"] == 25  # day 90 (100 clicks) excluded
    assert s1["active_days"] == 3  # days -5, 10, 45
    assert s1["max_daily_clicks"] == 15  # day 45: 10 + 5
    assert s1["pre_start_clicks"] == 4
    assert s1["early_window_clicks"] == 6
    assert s1["recent_window_clicks"] == 15
    assert s1["clicks_resource"] == 9  # 4 + 5 (day 90 excluded)
    assert s1["clicks_forumng"] == 6
    assert s1["clicks_other"] == 10  # glossary mapped to other
    assert s1["unique_activity_types"] == 3
    assert s1["days_since_last_activity"] == 15.0  # 60 - 45

    s2 = vle_feats[vle_feats["id_student"] == 1002].iloc[0]
    assert s2["has_vle_activity"] == 0
    assert s2["total_clicks"] == 0
    assert s2["days_since_last_activity"] == 61.0


def test_build_feature_dataset_end_to_end_no_leakage() -> None:
    tables = _make_feature_test_tables()
    df = build_feature_dataset(tables, cutoff_day=60, include_sensitive_features=False)

    assert len(df) == 2
    assert "final_result" not in df.columns
    assert "date_unregistration" not in df.columns
    assert df.loc[df["id_student"] == 1002, "target"].iloc[0] == 1
