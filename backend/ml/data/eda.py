from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

matplotlib.use("Agg")

logger = logging.getLogger(__name__)


def inspect_dataset(df: pd.DataFrame, table_name: str = "student_dropout") -> dict[str, Any]:
    """Compute structural, missingness, duplicate, and distribution statistics."""
    missing_counts = df.isna().sum()
    missing_pct = (missing_counts / max(len(df), 1) * 100).round(3)

    columns_info = [
        {
            "column": col,
            "dtype": str(df[col].dtype),
            "missing_count": int(missing_counts[col]),
            "missing_pct": float(missing_pct[col]),
            "nunique": int(df[col].nunique(dropna=True)),
        }
        for col in df.columns
    ]

    categorical_distributions: dict[str, dict[str, int]] = {}
    for col in df.select_dtypes(include=["object", "category", "string", "bool"]).columns:
        vc = df[col].fillna("<MISSING>").value_counts()
        categorical_distributions[col] = {str(k): int(v) for k, v in vc.items()}

    numeric_summary: dict[str, dict[str, float]] = {}
    for col in df.select_dtypes(include=["number"]).columns:
        numeric_summary[col] = {
            "min": float(df[col].min()),
            "median": float(df[col].median()),
            "mean": float(df[col].mean()),
            "max": float(df[col].max()),
            "std": float(df[col].std()),
        }

    return {
        "table": table_name,
        "num_rows": int(len(df)),
        "num_cols": int(df.shape[1]),
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "columns": columns_info,
        "categorical_distributions": categorical_distributions,
        "numeric_summary": numeric_summary,
    }


def inspect_dropout_target(df: pd.DataFrame) -> dict[str, Any]:
    """Analyze Dropped_Out target distribution and Final_Grade leakage relationship."""
    vc = df["Dropped_Out"].value_counts()
    dropped_count = int(vc.get(True, 0))
    retained_count = int(vc.get(False, 0))
    total = len(df)

    final_grade_lt_10 = (df["Final_Grade"] < 10) == df["Dropped_Out"]
    return {
        "total_records": int(total),
        "dropped_out_true_count": dropped_count,
        "dropped_out_false_count": retained_count,
        "dropped_out_pct": round(dropped_count / max(total, 1) * 100, 2),
        "retained_pct": round(retained_count / max(total, 1) * 100, 2),
        "imbalance_ratio_neg_to_pos": round(retained_count / max(dropped_count, 1), 2),
        "final_grade_lt_10_exact_match": bool(final_grade_lt_10.all()),
        "min_final_grade_retained": int(df.loc[~df["Dropped_Out"], "Final_Grade"].min()),
        "max_final_grade_dropped_out": int(df.loc[df["Dropped_Out"], "Final_Grade"].max()),
        "school_dropout_rates": {
            str(school): round(float(grp["Dropped_Out"].mean() * 100), 2)
            for school, grp in df.groupby("School")
        },
    }


def generate_eda_visualizations(df: pd.DataFrame, output_dir: Path) -> list[Path]:
    """Generate and save EDA charts for the Kaggle student dropout dataset."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", palette="Set2")
    saved: list[Path] = []

    plot_df = df.copy()
    plot_df["Outcome"] = plot_df["Dropped_Out"].map(
        {True: "Dropped Out (1)", False: "Retained (0)"}
    )

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    vc = plot_df["Outcome"].value_counts()
    sns.barplot(x=vc.index, y=vc.values, ax=axes[0], hue=vc.index, legend=False)
    axes[0].set_title("Student Dropout Distribution (N = 649)")
    axes[0].set_ylabel("Students")
    for idx, val in enumerate(vc.values):
        axes[0].text(idx, val + 8, f"{val} ({val/len(df)*100:.1f}%)", ha="center", fontsize=9)

    sns.countplot(data=plot_df, x="School", hue="Outcome", ax=axes[1])
    axes[1].set_title("Dropout Distribution by School (GP vs MS)")
    axes[1].set_ylabel("Students")
    fig.tight_layout()
    p1 = output_dir / "final_result_distribution.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved.append(p1)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    sns.boxplot(data=plot_df, x="Outcome", y="Grade_1", ax=axes[0])
    axes[0].set_title("Period 1 Grade (Grade_1) by Outcome")
    sns.boxplot(data=plot_df, x="Outcome", y="Grade_2", ax=axes[1])
    axes[1].set_title("Period 2 Grade (Grade_2) by Outcome")
    fig.tight_layout()
    p2 = output_dir / "assessment_scores_by_outcome.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    saved.append(p2)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    sns.boxplot(data=plot_df, x="Outcome", y="Number_of_Absences", ax=axes[0])
    axes[0].set_title("Number of Absences by Outcome")
    sns.countplot(data=plot_df, x="Number_of_Failures", hue="Outcome", ax=axes[1])
    axes[1].set_title("Prior Failures by Outcome")
    fig.tight_layout()
    p3 = output_dir / "vle_clicks_by_outcome.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved.append(p3)

    return saved


def run_full_eda(
    df: pd.DataFrame,
    figures_dir: Path,
    report_json_path: Path | None = None,
) -> dict[str, Any]:
    """Run complete EDA on the Kaggle student dropout dataset."""
    summary = inspect_dataset(df)
    target_analysis = inspect_dropout_target(df)
    figures = generate_eda_visualizations(df, figures_dir)

    report = {
        "dataset": summary,
        "target_analysis": target_analysis,
        "generated_figures": [str(p.as_posix()) for p in figures],
    }
    if report_json_path is not None:
        report_json_path.parent.mkdir(parents=True, exist_ok=True)
        report_json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
