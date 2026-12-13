from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

matplotlib.use("Agg")

logger = logging.getLogger(__name__)

CANDIDATE_KEYS: dict[str, list[str]] = {
    "courses": ["code_module", "code_presentation"],
    "assessments": ["id_assessment"],
    "vle": ["id_site"],
    "studentInfo": ["code_module", "code_presentation", "id_student"],
    "studentRegistration": ["code_module", "code_presentation", "id_student"],
    "studentAssessment": ["id_assessment", "id_student"],
    "studentVle": ["code_module", "code_presentation", "id_student", "id_site", "date"],
}


def inspect_table(name: str, df: pd.DataFrame) -> dict[str, Any]:
    """Compute structural, missingness, duplicate, and uniqueness statistics for a table."""
    missing_counts = df.isna().sum()
    missing_pct = (missing_counts / max(len(df), 1) * 100).round(3)

    columns_info = []
    for col in df.columns:
        qmark_count = int((df[col].astype(str) == "?").sum()) if df[col].dtype == "object" or str(df[col].dtype).startswith("str") else 0
        columns_info.append(
            {
                "column": col,
                "dtype": str(df[col].dtype),
                "missing_count": int(missing_counts[col]),
                "missing_pct": float(missing_pct[col]),
                "question_mark_sentinel_count": qmark_count,
                "nunique": int(df[col].nunique(dropna=True)),
            }
        )

    key_cols = CANDIDATE_KEYS.get(name, [])
    key_is_unique: bool | None = None
    key_duplicate_count: int | None = None
    if key_cols and all(col in df.columns for col in key_cols):
        dup_mask = df.duplicated(subset=key_cols, keep=False)
        key_duplicate_count = int(dup_mask.sum())
        key_is_unique = key_duplicate_count == 0

    categorical_distributions: dict[str, dict[str, int]] = {}
    for col in df.select_dtypes(include=["object", "category", "string"]).columns:
        if df[col].nunique(dropna=False) <= 25:
            vc = df[col].fillna("<MISSING>").value_counts()
            categorical_distributions[col] = {str(k): int(v) for k, v in vc.items()}

    return {
        "table": name,
        "num_rows": int(len(df)),
        "num_cols": int(df.shape[1]),
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "candidate_key": key_cols,
        "candidate_key_unique": key_is_unique,
        "candidate_key_duplicate_rows": key_duplicate_count,
        "columns": columns_info,
        "categorical_distributions": categorical_distributions,
    }


def inspect_withdrawn_outcome(tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Analyze final_result distribution and consistency with studentRegistration."""
    student_info = tables["studentInfo"]
    student_reg = tables["studentRegistration"]

    outcome_counts = student_info["final_result"].value_counts()
    outcome_pct = (outcome_counts / len(student_info) * 100).round(2)

    merged = student_info.merge(
        student_reg,
        on=["code_module", "code_presentation", "id_student"],
        how="left",
        indicator=True,
    )

    merged["date_unregistration_num"] = pd.to_numeric(
        merged["date_unregistration"], errors="coerce"
    )
    withdrawn = merged[merged["final_result"] == "Withdrawn"]
    non_withdrawn = merged[merged["final_result"] != "Withdrawn"]

    unreg_stats = {
        "total_enrollments": int(len(student_info)),
        "final_result_counts": {str(k): int(v) for k, v in outcome_counts.items()},
        "final_result_pct": {str(k): float(v) for k, v in outcome_pct.items()},
        "withdrawn_count": int(len(withdrawn)),
        "non_withdrawn_count": int(len(non_withdrawn)),
        "withdrawn_with_unregistration_date": int(withdrawn["date_unregistration_num"].notna().sum()),
        "withdrawn_missing_unregistration_date": int(withdrawn["date_unregistration_num"].isna().sum()),
        "non_withdrawn_with_unregistration_date": int(
            non_withdrawn["date_unregistration_num"].notna().sum()
        ),
        "unregistration_date_min": float(withdrawn["date_unregistration_num"].min()),
        "unregistration_date_median": float(withdrawn["date_unregistration_num"].median()),
        "unregistration_date_max": float(withdrawn["date_unregistration_num"].max()),
        "pre_course_withdrawals_day_lt_0": int((withdrawn["date_unregistration_num"] < 0).sum()),
    }
    return unreg_stats


def inspect_relationships(tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Check referential integrity and join coverage across OULAD tables."""
    courses = tables["courses"]
    assessments = tables["assessments"]
    vle = tables["vle"]
    student_info = tables["studentInfo"]
    student_reg = tables["studentRegistration"]
    student_assess = tables["studentAssessment"]
    student_vle = tables["studentVle"]

    course_keys = set(zip(courses["code_module"], courses["code_presentation"]))
    si_course_keys = set(zip(student_info["code_module"], student_info["code_presentation"]))

    si_keys = set(
        zip(
            student_info["code_module"],
            student_info["code_presentation"],
            student_info["id_student"],
        )
    )
    sr_keys = set(
        zip(
            student_reg["code_module"],
            student_reg["code_presentation"],
            student_reg["id_student"],
        )
    )

    assess_ids = set(assessments["id_assessment"])
    sa_assess_ids = set(student_assess["id_assessment"])
    si_student_ids = set(student_info["id_student"])
    sa_student_ids = set(student_assess["id_student"])

    vle_site_ids = set(vle["id_site"])
    svle_site_ids = set(student_vle["id_site"].unique())
    svle_student_ids = set(student_vle["id_student"].unique())

    return {
        "unique_students_in_studentInfo": len(si_student_ids),
        "total_enrollments_in_studentInfo": int(len(student_info)),
        "multi_course_students": int(
            (student_info.groupby("id_student").size() > 1).sum()
        ),
        "studentInfo_courses_not_in_courses": len(si_course_keys - course_keys),
        "studentInfo_not_in_studentRegistration": len(si_keys - sr_keys),
        "studentRegistration_not_in_studentInfo": len(sr_keys - si_keys),
        "studentAssessment_orphan_id_assessment": len(sa_assess_ids - assess_ids),
        "studentAssessment_orphan_id_student": len(sa_student_ids - si_student_ids),
        "studentVle_orphan_id_site": len(svle_site_ids - vle_site_ids),
        "studentVle_orphan_id_student": len(svle_student_ids - si_student_ids),
        "enrollments_with_any_assessment": int(
            student_info["id_student"].isin(sa_student_ids).sum()
        ),
        "enrollments_with_any_vle_activity": int(
            student_info["id_student"].isin(svle_student_ids).sum()
        ),
    }


def generate_eda_visualizations(
    tables: dict[str, pd.DataFrame],
    output_dir: Path,
) -> list[Path]:
    """Generate and save EDA charts to output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", palette="Set2")
    saved_paths: list[Path] = []

    student_info = tables["studentInfo"]
    student_reg = tables["studentRegistration"]
    student_assess = tables["studentAssessment"]
    assessments = tables["assessments"]
    student_vle = tables["studentVle"]

    # 1. Final result distribution (4-class + binary target)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    order = ["Pass", "Withdrawn", "Fail", "Distinction"]
    counts = student_info["final_result"].value_counts().reindex(order)
    sns.barplot(x=counts.index, y=counts.values, ax=axes[0], hue=counts.index, legend=False)
    axes[0].set_title("OULAD Final Result Distribution (4-Class)")
    axes[0].set_ylabel("Student-Course Enrollments")
    axes[0].set_xlabel("Final Result")
    for idx, val in enumerate(counts.values):
        axes[0].text(idx, val + 200, f"{val:,}", ha="center", fontsize=9)

    binary_counts = (
        student_info["final_result"]
        .apply(lambda x: "Withdrawn (1)" if x == "Withdrawn" else "Non-Withdrawn (0)")
        .value_counts()
    )
    sns.barplot(
        x=binary_counts.index,
        y=binary_counts.values,
        ax=axes[1],
        hue=binary_counts.index,
        legend=False,
    )
    axes[1].set_title("Binary Target Mapping (Withdrawn vs Non-Withdrawn)")
    axes[1].set_ylabel("Student-Course Enrollments")
    axes[1].set_xlabel("Target Class")
    for idx, val in enumerate(binary_counts.values):
        pct = val / len(student_info) * 100
        axes[1].text(idx, val + 300, f"{val:,} ({pct:.1f}%)", ha="center", fontsize=9)

    fig.tight_layout()
    p1 = output_dir / "final_result_distribution.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved_paths.append(p1)

    # 2. Missing values (NaN + '?' sentinel) summary across tables
    missing_rows = []
    for table_name, df in tables.items():
        for col in df.columns:
            na_count = int(df[col].isna().sum())
            q_count = (
                int((df[col].astype(str) == "?").sum())
                if df[col].dtype == "object" or str(df[col].dtype).startswith("str")
                else 0
            )
            pct = (na_count + q_count) / max(len(df), 1) * 100
            if pct > 0:
                missing_rows.append({"column": f"{table_name}.{col}", "missing_pct": pct})
    if missing_rows:
        miss_df = pd.DataFrame(missing_rows).sort_values("missing_pct", ascending=True)
        fig, ax = plt.subplots(figsize=(9, max(3.5, 0.45 * len(miss_df))))
        ax.barh(miss_df["column"], miss_df["missing_pct"], color="#e07a5f")
        ax.set_xlabel("Missing Values (%)")
        ax.set_title("Columns with Missing Values Across OULAD Tables")
        for idx, val in enumerate(miss_df["missing_pct"]):
            ax.text(val + 0.5, idx, f"{val:.2f}%", va="center", fontsize=8)
        fig.tight_layout()
        p2 = output_dir / "missing_values_summary.png"
        fig.savefig(p2, dpi=150)
        plt.close(fig)
        saved_paths.append(p2)

    # 3. Unregistration timing for Withdrawn students
    merged_reg = student_info.merge(
        student_reg, on=["code_module", "code_presentation", "id_student"], how="left"
    )
    withdrawn_dates = pd.to_numeric(
        merged_reg.loc[merged_reg["final_result"] == "Withdrawn", "date_unregistration"],
        errors="coerce",
    ).dropna()
    fig, ax = plt.subplots(figsize=(9, 4.5))
    sns.histplot(withdrawn_dates, bins=40, kde=True, ax=ax, color="#3d405b")
    ax.axvline(0, color="red", linestyle="--", linewidth=1.2, label="Course Start (Day 0)")
    ax.set_title("Unregistration Day Distribution for Withdrawn Enrollments")
    ax.set_xlabel("Days Relative to Module Presentation Start")
    ax.set_ylabel("Count")
    ax.legend()
    fig.tight_layout()
    p3 = output_dir / "unregistration_timing.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved_paths.append(p3)

    # 4. Mean assessment score by final_result
    sa_merged = student_assess.merge(
        assessments[["id_assessment", "code_module", "code_presentation"]],
        on="id_assessment",
        how="left",
    )
    sa_merged["score_num"] = pd.to_numeric(sa_merged["score"], errors="coerce")
    mean_scores = (
        sa_merged.groupby(["code_module", "code_presentation", "id_student"], as_index=False)[
            "score_num"
        ]
        .mean()
        .rename(columns={"score_num": "score"})
        .merge(student_info, on=["code_module", "code_presentation", "id_student"], how="inner")
    )
    fig, ax = plt.subplots(figsize=(9, 4.5))
    sns.boxplot(data=mean_scores, x="final_result", y="score", order=order, ax=ax)
    ax.set_title("Mean Assessment Score by Final Result")
    ax.set_xlabel("Final Result")
    ax.set_ylabel("Mean Assessment Score")
    fig.tight_layout()
    p4 = output_dir / "assessment_scores_by_outcome.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    saved_paths.append(p4)

    # 5. Total VLE clicks (log1p) by final_result
    vle_agg = (
        student_vle.groupby(["code_module", "code_presentation", "id_student"], as_index=False)[
            "sum_click"
        ]
        .sum()
        .merge(student_info, on=["code_module", "code_presentation", "id_student"], how="right")
    )
    vle_agg["sum_click"] = vle_agg["sum_click"].fillna(0)
    vle_agg["log1p_clicks"] = np.log1p(vle_agg["sum_click"])
    fig, ax = plt.subplots(figsize=(9, 4.5))
    sns.boxplot(data=vle_agg, x="final_result", y="log1p_clicks", order=order, ax=ax)
    ax.set_title("Total VLE Clicks (log1p) by Final Result")
    ax.set_xlabel("Final Result")
    ax.set_ylabel("log(1 + Total VLE Clicks)")
    fig.tight_layout()
    p5 = output_dir / "vle_clicks_by_outcome.png"
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    saved_paths.append(p5)

    return saved_paths


def run_full_eda(
    tables: dict[str, pd.DataFrame],
    figures_dir: Path,
    report_json_path: Path | None = None,
) -> dict[str, Any]:
    """Run complete EDA across all OULAD tables and save visualizations."""
    table_summaries = {name: inspect_table(name, df) for name, df in sorted(tables.items())}
    withdrawn_analysis = inspect_withdrawn_outcome(tables)
    relationships = inspect_relationships(tables)
    figures = generate_eda_visualizations(tables, figures_dir)

    report = {
        "tables": table_summaries,
        "withdrawn_analysis": withdrawn_analysis,
        "relationships": relationships,
        "generated_figures": [str(p.as_posix()) for p in figures],
    }

    if report_json_path is not None:
        report_json_path.parent.mkdir(parents=True, exist_ok=True)
        report_json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report
