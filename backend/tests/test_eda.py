import pandas as pd

from ml.data.eda import inspect_dataset, inspect_dropout_target


def test_inspect_dataset_computes_shape_and_duplicates() -> None:
    df = pd.DataFrame(
        {
            "School": ["GP", "GP", "MS"],
            "Age": [18, 18, 17],
            "Grade_1": [12, 12, 8],
            "Dropped_Out": [False, False, True],
        }
    )

    summary = inspect_dataset(df)
    assert summary["num_rows"] == 3
    assert summary["num_cols"] == 4
    assert summary["exact_duplicate_rows"] == 1


def test_inspect_dropout_target_checks_final_grade_and_school_rates() -> None:
    df = pd.DataFrame(
        {
            "School": ["GP", "GP", "MS", "MS"],
            "Final_Grade": [12, 15, 8, 11],
            "Dropped_Out": [False, False, True, False],
        }
    )

    stats = inspect_dropout_target(df)
    assert stats["total_records"] == 4
    assert stats["dropped_out_true_count"] == 1
    assert stats["dropped_out_false_count"] == 3
    assert stats["final_grade_lt_10_exact_match"] is True
    assert stats["school_dropout_rates"] == {"GP": 0.0, "MS": 50.0}
