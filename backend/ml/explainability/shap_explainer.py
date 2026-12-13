from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap

matplotlib.use("Agg")

logger = logging.getLogger(__name__)

HUMAN_READABLE_FEATURE_NAMES: dict[str, str] = {
    "total_clicks": "Total VLE Clicks (by Day 60)",
    "log1p_total_clicks": "Log Total VLE Clicks",
    "active_days": "Active Learning Days (by Day 60)",
    "activity_rate": "VLE Activity Rate",
    "days_since_last_activity": "Days Since Last VLE Activity",
    "last_active_day": "Last Active Day in VLE",
    "first_active_day": "First Active Day in VLE",
    "recent_window_clicks": "Recent VLE Clicks (Days 31-60)",
    "early_window_clicks": "Early VLE Clicks (Days 0-30)",
    "pre_start_clicks": "Pre-Course VLE Clicks",
    "engagement_trend_ratio": "Engagement Momentum (Recent vs Early)",
    "assessments_submitted_count": "Assessments Submitted (by Day 60)",
    "assessment_completion_rate": "Assessment Completion Rate",
    "mean_score": "Mean Assessment Score",
    "weighted_mean_score": "Weighted Mean Assessment Score",
    "late_submissions_count": "Late Assessment Submissions",
    "late_submission_ratio": "Late Submission Ratio",
    "mean_submission_delay": "Average Submission Delay (Days)",
    "has_any_assessment": "Has Any Assessment Submission",
    "has_vle_activity": "Has Any VLE Activity",
    "date_registration": "Course Registration Day",
    "days_registered_before_start": "Days Registered Before Start",
    "num_of_prev_attempts": "Previous Module Attempts",
    "studied_credits": "Total Studied Credits",
    "module_presentation_length": "Course Length (Days)",
    "unique_sites_accessed": "Distinct VLE Materials Accessed",
    "unique_activity_types": "Distinct VLE Activity Types Used",
}


def _clean_feature_name(transformed_name: str) -> str:
    """Strip sklearn ColumnTransformer prefixes (num__, cat__) for readability."""
    if "__" in transformed_name:
        return transformed_name.split("__", 1)[1]
    return transformed_name


def _format_display_label(clean_name: str) -> str:
    if clean_name in HUMAN_READABLE_FEATURE_NAMES:
        return HUMAN_READABLE_FEATURE_NAMES[clean_name]
    if clean_name.startswith("clicks_"):
        cat = clean_name.removeprefix("clicks_").replace("_", " ").title()
        return f"VLE Clicks: {cat}"
    return clean_name.replace("_", " ").title()


def _extract_positive_class_shap(
    raw_shap_values: Any,
    expected_value: Any,
) -> tuple[np.ndarray, float]:
    """Normalize SHAP values and expected value to positive class (Withdrawn=1)."""
    if isinstance(raw_shap_values, list):
        # Older SHAP binary classifier list: [class_0, class_1]
        arr = np.asarray(raw_shap_values[1], dtype=float)
    else:
        arr = np.asarray(raw_shap_values, dtype=float)
        if arr.ndim == 3 and arr.shape[-1] == 2:
            arr = arr[:, :, 1]

    if isinstance(expected_value, (list, tuple, np.ndarray)):
        ev_arr = np.asarray(expected_value, dtype=float).ravel()
        base_val = float(ev_arr[1] if len(ev_arr) > 1 else ev_arr[0])
    else:
        base_val = float(expected_value)

    return arr, base_val


class ShapExplanationService:
    """Reusable SHAP explanation service bound to a trained sklearn/XGBoost pipeline."""

    def __init__(
        self,
        bundle: dict[str, Any],
        background_sample: np.ndarray | None = None,
    ) -> None:
        self.pipeline = bundle["pipeline"]
        self.preprocessor = self.pipeline.named_steps["preprocessor"]
        self.classifier = self.pipeline.named_steps["classifier"]
        self.algorithm: str = bundle.get("algorithm", "unknown")
        self.feature_columns: list[str] = list(bundle["feature_columns"])
        self.operating_threshold: float = float(bundle.get("operating_threshold", 0.50))

        raw_names = bundle.get("transformed_feature_names")
        if raw_names is None:
            raw_names = list(self.preprocessor.get_feature_names_out())
        self.transformed_feature_names: list[str] = list(raw_names)
        self.clean_feature_names: list[str] = [
            _clean_feature_name(name) for name in self.transformed_feature_names
        ]

        if hasattr(self.classifier, "feature_importances_") or "XGB" in type(
            self.classifier
        ).__name__:
            self.explainer = shap.TreeExplainer(self.classifier)
        else:
            if background_sample is None:
                background_sample = np.zeros((1, len(self.transformed_feature_names)))
            self.explainer = shap.LinearExplainer(self.classifier, background_sample)

    @classmethod
    def from_artifact(
        cls,
        model_path: Path,
        background_df: pd.DataFrame | None = None,
    ) -> ShapExplanationService:
        """Load trained model bundle from disk and initialize SHAP explainer."""
        bundle = joblib.load(model_path)
        bg_transformed = None
        if background_df is not None:
            preprocessor = bundle["pipeline"].named_steps["preprocessor"]
            bg_transformed = preprocessor.transform(background_df[bundle["feature_columns"]])
        return cls(bundle=bundle, background_sample=bg_transformed)

    def _compute_shap(self, X_df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, float]:
        X_ordered = X_df[self.feature_columns]
        X_transformed = self.preprocessor.transform(X_ordered)
        raw_shap = self.explainer.shap_values(X_transformed)
        shap_matrix, base_value = _extract_positive_class_shap(
            raw_shap, self.explainer.expected_value
        )
        return X_transformed, shap_matrix, base_value

    def explain_prediction(
        self,
        record_df: pd.DataFrame,
        top_k: int = 8,
    ) -> dict[str, Any]:
        """Predict withdrawal risk for a single student-course record and explain with SHAP."""
        if len(record_df) != 1:
            raise ValueError(f"Expected 1 record for single explanation, got {len(record_df)}")

        X_ordered = record_df[self.feature_columns]
        risk_prob = float(self.pipeline.predict_proba(X_ordered)[0, 1])
        predicted_withdrawn = risk_prob >= self.operating_threshold

        if risk_prob >= 0.65:
            risk_level = "High"
        elif risk_prob >= self.operating_threshold:
            risk_level = "Moderate"
        else:
            risk_level = "Low"

        X_transformed, shap_matrix, base_value = self._compute_shap(record_df)
        shap_row = shap_matrix[0]
        feat_vals = X_transformed[0]

        contributions = []
        for idx, (clean_name, shap_val, t_val) in enumerate(
            zip(self.clean_feature_names, shap_row, feat_vals)
        ):
            raw_val = (
                record_df[clean_name].iloc[0] if clean_name in record_df.columns else float(t_val)
            )
            if isinstance(raw_val, (np.generic,)):
                raw_val = raw_val.item()
            contributions.append(
                {
                    "feature": clean_name,
                    "display_name": _format_display_label(clean_name),
                    "value": raw_val,
                    "shap_value": float(shap_val),
                    "direction": (
                        "increases_risk" if shap_val > 0 else "decreases_risk"
                    ),
                }
            )

        sorted_by_abs = sorted(
            contributions, key=lambda item: abs(item["shap_value"]), reverse=True
        )
        positive_factors = [
            c for c in sorted_by_abs if c["shap_value"] > 0
        ][:top_k]
        negative_factors = [
            c for c in sorted_by_abs if c["shap_value"] < 0
        ][:top_k]

        return {
            "algorithm": self.algorithm,
            "withdrawal_probability": round(risk_prob, 6),
            "operating_threshold": self.operating_threshold,
            "predicted_withdrawn": bool(predicted_withdrawn),
            "risk_level": risk_level,
            "base_value": float(base_value),
            "shap_sum": float(np.sum(shap_row)),
            "top_contributing_factors": sorted_by_abs[:top_k],
            "positive_risk_factors": positive_factors,
            "negative_risk_factors": negative_factors,
            "all_contributions": sorted_by_abs,
        }

    def compute_global_importance(
        self,
        sample_df: pd.DataFrame,
        max_samples: int = 500,
        random_state: int = 42,
    ) -> tuple[list[dict[str, Any]], np.ndarray, np.ndarray]:
        """Compute mean(|SHAP|) global feature importance across a representative sample."""
        if len(sample_df) > max_samples:
            sample_df = sample_df.sample(n=max_samples, random_state=random_state)

        X_transformed, shap_matrix, _ = self._compute_shap(sample_df)
        mean_abs_shap = np.mean(np.abs(shap_matrix), axis=0)

        importance = [
            {
                "feature": clean_name,
                "display_name": _format_display_label(clean_name),
                "mean_abs_shap": float(val),
            }
            for clean_name, val in zip(self.clean_feature_names, mean_abs_shap)
        ]
        importance.sort(key=lambda item: item["mean_abs_shap"], reverse=True)
        return importance, shap_matrix, X_transformed

    def generate_shap_visualizations(
        self,
        sample_df: pd.DataFrame,
        figures_dir: Path,
        max_samples: int = 500,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Generate SHAP summary beeswarm plot and global importance bar chart."""
        figures_dir.mkdir(parents=True, exist_ok=True)
        importance, shap_matrix, X_transformed = self.compute_global_importance(
            sample_df=sample_df, max_samples=max_samples
        )
        display_labels = [_format_display_label(c) for c in self.clean_feature_names]

        # 1. SHAP Summary Beeswarm Plot
        plt.figure(figsize=(10, 6.5))
        shap.summary_plot(
            shap_matrix,
            X_transformed,
            feature_names=display_labels,
            max_display=15,
            show=False,
        )
        plt.title(f"SHAP Summary Plot ({self.algorithm.upper()})")
        plt.tight_layout()
        beeswarm_path = figures_dir / "shap_summary_beeswarm.png"
        plt.savefig(beeswarm_path, dpi=150, bbox_inches="tight")
        plt.close()

        # 2. Global Feature Importance Bar Chart (Top 15)
        top_15 = importance[:15][::-1]
        fig, ax = plt.subplots(figsize=(9.5, 6))
        ax.barh(
            [item["display_name"] for item in top_15],
            [item["mean_abs_shap"] for item in top_15],
            color="#2a9d8f",
        )
        ax.set_xlabel("Mean |SHAP Value| (Impact on Withdrawal Log-Odds)")
        ax.set_title(f"Top 15 Global Features Driving Withdrawal Risk ({self.algorithm.upper()})")
        ax.grid(axis="x", alpha=0.3)
        fig.tight_layout()
        bar_path = figures_dir / "shap_global_importance.png"
        fig.savefig(bar_path, dpi=150)
        plt.close(fig)

        return importance, [str(beeswarm_path.as_posix()), str(bar_path.as_posix())]


def save_global_shap_artifacts(
    importance: list[dict[str, Any]],
    figures: list[str],
    output_path: Path,
) -> None:
    """Persist global SHAP feature importance and figure paths as JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(
            {
                "global_feature_importance": importance,
                "generated_figures": figures,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
