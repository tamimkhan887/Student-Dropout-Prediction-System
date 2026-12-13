import pandas as pd

from ml.data.eda import inspect_table, inspect_withdrawn_outcome


def test_inspect_table_detects_question_mark_sentinels_and_duplicates() -> None:
    df = pd.DataFrame(
        {
            "id_student": [1, 1, 2],
            "code_module": ["AAA", "AAA", "BBB"],
            "code_presentation": ["2014J", "2014J", "2014J"],
            "imd_band": ["?", "10-20", "20-30%"],
        }
    )

    summary = inspect_table("studentInfo", df)

    assert summary["num_rows"] == 3
    assert summary["num_cols"] == 4
    assert summary["candidate_key_unique"] is False
    assert summary["candidate_key_duplicate_rows"] == 2

    imd_col = next(col for col in summary["columns"] if col["column"] == "imd_band")
    assert imd_col["question_mark_sentinel_count"] == 1


def test_inspect_withdrawn_outcome_computes_counts_and_unregistration_stats() -> None:
    student_info = pd.DataFrame(
        {
            "code_module": ["AAA", "AAA", "AAA", "AAA"],
            "code_presentation": ["2014J", "2014J", "2014J", "2014J"],
            "id_student": [1, 2, 3, 4],
            "final_result": ["Withdrawn", "Pass", "Fail", "Distinction"],
        }
    )
    student_reg = pd.DataFrame(
        {
            "code_module": ["AAA", "AAA", "AAA", "AAA"],
            "code_presentation": ["2014J", "2014J", "2014J", "2014J"],
            "id_student": [1, 2, 3, 4],
            "date_registration": [-20, -15, -10, -5],
            "date_unregistration": ["15", "?", "?", "?"],
        }
    )

    stats = inspect_withdrawn_outcome(
        {"studentInfo": student_info, "studentRegistration": student_reg}
    )

    assert stats["total_enrollments"] == 4
    assert stats["withdrawn_count"] == 1
    assert stats["non_withdrawn_count"] == 3
    assert stats["withdrawn_with_unregistration_date"] == 1
    assert stats["non_withdrawn_with_unregistration_date"] == 0
    assert stats["unregistration_date_median"] == 15.0
