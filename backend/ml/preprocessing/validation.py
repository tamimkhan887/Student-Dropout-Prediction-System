from __future__ import annotations

import pandas as pd

REQUIRED_RAW_COLUMNS: tuple[str, ...] = (
    "School",
    "Gender",
    "Age",
    "Address",
    "Family_Size",
    "Parental_Status",
    "Mother_Education",
    "Father_Education",
    "Mother_Job",
    "Father_Job",
    "Reason_for_Choosing_School",
    "Guardian",
    "Travel_Time",
    "Study_Time",
    "Number_of_Failures",
    "School_Support",
    "Family_Support",
    "Extra_Paid_Class",
    "Extra_Curricular_Activities",
    "Attended_Nursery",
    "Wants_Higher_Education",
    "Internet_Access",
    "In_Relationship",
    "Family_Relationship",
    "Free_Time",
    "Going_Out",
    "Weekend_Alcohol_Consumption",
    "Weekday_Alcohol_Consumption",
    "Health_Status",
    "Number_of_Absences",
    "Grade_1",
    "Grade_2",
    "Final_Grade",
    "Dropped_Out",
)

REQUIRED_FEATURE_INPUT_COLUMNS: tuple[str, ...] = tuple(
    c for c in REQUIRED_RAW_COLUMNS if c not in ("Final_Grade", "Dropped_Out")
)

LEAKAGE_COLUMNS: tuple[str, ...] = ("Dropped_Out", "Final_Grade")


def validate_raw_dataset(df: pd.DataFrame) -> None:
    """Validate that all 34 required columns are present and non-empty."""
    if df.empty:
        raise ValueError("Raw dataset is empty.")
    missing = [col for col in REQUIRED_RAW_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")


def validate_processed_records(df: pd.DataFrame) -> None:
    """Validate binary target, unique id_student, and absence of leakage columns."""
    if df.empty:
        raise ValueError("Processed dataset is empty.")

    if "id_student" not in df.columns:
        raise ValueError("Missing 'id_student' identifier column.")

    if df["id_student"].duplicated().any():
        dup_count = int(df["id_student"].duplicated().sum())
        raise ValueError(f"Duplicate id_student records found: {dup_count}")

    for leak_col in LEAKAGE_COLUMNS:
        if leak_col in df.columns:
            raise ValueError(f"Potential target leakage column present: '{leak_col}'")

    if "target" not in df.columns:
        raise ValueError("Missing 'target' column in processed dataset.")

    unique_targets = set(df["target"].dropna().unique().tolist())
    if not unique_targets.issubset({0, 1}):
        raise ValueError(f"Target column must be binary {{0, 1}}, found: {unique_targets}")
