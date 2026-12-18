import numpy as np
import pandas as pd
import pytest

from ml.preprocessing.pipeline import (
    build_clean_student_dataset,
    build_preprocessor,
    map_dropped_out_to_binary,
    split_stratified,
)
from ml.preprocessing.validation import (
    REQUIRED_RAW_COLUMNS,
    validate_processed_records,
    validate_raw_dataset,
)


def make_synthetic_kaggle_df(n: int = 20) -> pd.DataFrame:
    rows = []
    for idx in range(n):
        final_grade = 7 if idx % 4 == 0 else 13
        rows.append(
            {
                "School": "GP" if idx % 2 == 0 else "MS",
                "Gender": "F" if idx % 2 == 0 else "M",
                "Age": 15 + (idx % 7),
                "Address": "U",
                "Family_Size": "GT3",
                "Parental_Status": "T",
                "Mother_Education": 3,
                "Father_Education": 3,
                "Mother_Job": "services",
                "Father_Job": "other",
                "Reason_for_Choosing_School": "course",
                "Guardian": "mother",
                "Travel_Time": 1,
                "Study_Time": 2,
                "Number_of_Failures": 1 if final_grade < 10 else 0,
                "School_Support": "yes",
                "Family_Support": "yes",
                "Extra_Paid_Class": "no",
                "Extra_Curricular_Activities": "no",
                "Attended_Nursery": "yes",
                "Wants_Higher_Education": "yes",
                "Internet_Access": "yes",
                "In_Relationship": "no",
                "Family_Relationship": 4,
                "Free_Time": 3,
                "Going_Out": 2,
                "Weekend_Alcohol_Consumption": 1,
                "Weekday_Alcohol_Consumption": 1,
                "Health_Status": 4,
                "Number_of_Absences": (10 + idx) if final_grade < 10 else idx,
                "Grade_1": 8 if final_grade < 10 else 13,
                "Grade_2": 7 if final_grade < 10 else 14,
                "Final_Grade": final_grade,
                "Dropped_Out": final_grade < 10,
            }
        )
    return pd.DataFrame(rows, columns=list(REQUIRED_RAW_COLUMNS))


def test_validate_raw_dataset_raises_on_missing_column() -> None:
    df = make_synthetic_kaggle_df(5).drop(columns=["Grade_1"])
    with pytest.raises(ValueError, match="missing required columns"):
        validate_raw_dataset(df)


def test_map_dropped_out_to_binary() -> None:
    mapped = map_dropped_out_to_binary(pd.Series([True, False, "True", "False"]))
    assert mapped.tolist() == [1, 0, 1, 0]

    with pytest.raises(ValueError, match="Unexpected Dropped_Out"):
        map_dropped_out_to_binary(pd.Series(["Unknown"]))


def test_build_clean_student_dataset_removes_leakage() -> None:
    df = make_synthetic_kaggle_df(12)
    clean = build_clean_student_dataset(df)

    assert "Dropped_Out" not in clean.columns
    assert "Final_Grade" not in clean.columns
    assert "target" in clean.columns
    assert "id_student" in clean.columns

    leaked = clean.copy()
    leaked["Final_Grade"] = 10
    with pytest.raises(ValueError, match="target leakage"):
        validate_processed_records(leaked)


def test_stratified_split_and_train_only_preprocessor() -> None:
    df = build_clean_student_dataset(make_synthetic_kaggle_df(40))
    splits = split_stratified(df, test_size=0.2, val_size=0.1, random_state=42)

    assert len(splits.train) + len(splits.val) + len(splits.test) == 40
    pre = build_preprocessor(["Age", "Grade_1", "Grade_2"], ["School", "Address"])
    x_train = pre.fit_transform(splits.train[["Age", "Grade_1", "Grade_2", "School", "Address"]])
    x_test = pre.transform(splits.test[["Age", "Grade_1", "Grade_2", "School", "Address"]])
    assert x_train.shape[1] == x_test.shape[1]
    assert not np.isnan(x_test).any()
