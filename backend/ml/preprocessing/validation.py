from __future__ import annotations

import pandas as pd

REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "courses": ("code_module", "code_presentation", "module_presentation_length"),
    "assessments": (
        "code_module",
        "code_presentation",
        "id_assessment",
        "assessment_type",
        "date",
        "weight",
    ),
    "vle": (
        "id_site",
        "code_module",
        "code_presentation",
        "activity_type",
        "week_from",
        "week_to",
    ),
    "studentInfo": (
        "code_module",
        "code_presentation",
        "id_student",
        "gender",
        "region",
        "highest_education",
        "imd_band",
        "age_band",
        "num_of_prev_attempts",
        "studied_credits",
        "disability",
        "final_result",
    ),
    "studentRegistration": (
        "code_module",
        "code_presentation",
        "id_student",
        "date_registration",
        "date_unregistration",
    ),
    "studentAssessment": (
        "id_assessment",
        "id_student",
        "date_submitted",
        "is_banked",
        "score",
    ),
    "studentVle": (
        "code_module",
        "code_presentation",
        "id_student",
        "id_site",
        "date",
        "sum_click",
    ),
}

ENROLLMENT_KEY: list[str] = ["code_module", "code_presentation", "id_student"]
LEAKAGE_COLUMNS: tuple[str, ...] = ("final_result", "date_unregistration")


def validate_raw_tables(tables: dict[str, pd.DataFrame]) -> None:
    """Validate that all required OULAD tables and columns are present."""
    missing_tables = [name for name in REQUIRED_COLUMNS if name not in tables]
    if missing_tables:
        raise ValueError(f"Missing required OULAD tables: {missing_tables}")

    for table_name, required_cols in REQUIRED_COLUMNS.items():
        df = tables[table_name]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(
                f"Table '{table_name}' is missing required columns: {missing_cols}"
            )


def validate_student_course_records(df: pd.DataFrame) -> None:
    """Validate 1:1 student-course granularity, binary target, and absence of leakage."""
    if df.empty:
        raise ValueError("Constructed student-course dataset is empty.")

    if df.duplicated(subset=ENROLLMENT_KEY).any():
        dup_count = int(df.duplicated(subset=ENROLLMENT_KEY).sum())
        raise ValueError(
            f"Duplicate student-course records found on {ENROLLMENT_KEY}: {dup_count}"
        )

    for leak_col in LEAKAGE_COLUMNS:
        if leak_col in df.columns:
            raise ValueError(f"Potential target leakage column present: '{leak_col}'")

    if "target" not in df.columns:
        raise ValueError("Missing 'target' column in processed dataset.")

    unique_targets = set(df["target"].dropna().unique().tolist())
    if not unique_targets.issubset({0, 1}):
        raise ValueError(f"Target column must be binary {{0, 1}}, found: {unique_targets}")
