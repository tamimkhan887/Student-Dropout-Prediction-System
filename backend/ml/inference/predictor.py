from __future__ import annotations

import json
import logging
import math
import time
from pathlib import Path
from typing import Any, Literal, Sequence

import joblib
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field, model_validator

from ml.explainability.shap_explainer import (
    ShapExplanationService,
    _extract_positive_class_shap,
    _format_display_label,
)

logger = logging.getLogger(__name__)

RiskCategory = Literal["Low Risk", "Medium Risk", "High Risk"]


class ModelLoadError(RuntimeError):
    """Raised when the trained model artifact or metadata cannot be loaded."""


class InvalidInferenceInputError(ValueError):
    """Raised when incoming student features fail validation."""


class RiskThresholdConfig(BaseModel):
    """Configurable risk category boundaries grounded in validation performance."""

    medium_threshold: float = Field(
        default=0.46,
        gt=0.0,
        lt=1.0,
        description="Validated operating threshold separating Low Risk from Medium Risk.",
    )
    high_threshold: float = Field(
        default=0.70,
        gt=0.0,
        lt=1.0,
        description="Threshold separating Medium Risk from High Risk.",
    )

    @model_validator(mode="after")
    def validate_ordering(self) -> RiskThresholdConfig:
        if self.medium_threshold >= self.high_threshold:
            raise ValueError(
                f"medium_threshold ({self.medium_threshold}) must be < high_threshold ({self.high_threshold})"
            )
        return self


class StudentCourseReference(BaseModel):
    """Unique identifier for a student record."""

    id_student: int = Field(..., ge=1)
    course_reference: str = Field(..., min_length=1)


class ContributingFactor(BaseModel):
    """Single SHAP feature contribution for an individual prediction."""

    feature: str
    display_name: str
    value: Any
    shap_value: float
    direction: Literal["increases_risk", "decreases_risk"]


class PredictionOutput(BaseModel):
    """Structured prediction and SHAP explanation for one student record."""

    student_course: StudentCourseReference
    withdrawal_probability: float = Field(..., ge=0.0, le=1.0)
    predicted_class: Literal[0, 1]
    risk_category: RiskCategory
    operating_threshold: float
    model_version: str
    algorithm: str
    top_contributing_factors: list[ContributingFactor]
    positive_risk_factors: list[ContributingFactor]
    negative_risk_factors: list[ContributingFactor]
    inference_time_ms: float


class BatchPredictionOutput(BaseModel):
    """Structured prediction and explanation results for a batch of records."""

    model_version: str
    algorithm: str
    operating_threshold: float
    total_records: int
    total_inference_time_ms: float
    avg_latency_ms_per_record: float
    predictions: list[PredictionOutput]


class DropoutInferenceService:
    """Production-style inference service loading trained pipeline, metadata, and SHAP."""

    def __init__(
        self,
        model_path: Path,
        config_path: Path | None = None,
        risk_thresholds: RiskThresholdConfig | None = None,
        model_version: str = "2.0.0",
    ) -> None:
        self.model_path = model_path
        self.config_path = config_path

        try:
            if not model_path.exists():
                raise FileNotFoundError(f"Model artifact not found: {model_path}")
            self.bundle: dict[str, Any] = joblib.load(model_path)
            if "pipeline" not in self.bundle or "feature_columns" not in self.bundle:
                raise KeyError("Model bundle missing required 'pipeline' or 'feature_columns'.")
        except Exception as exc:
            raise ModelLoadError(f"Failed to load model artifact from {model_path}: {exc}") from exc

        self.pipeline = self.bundle["pipeline"]
        self.algorithm: str = str(self.bundle.get("algorithm", "unknown"))
        self.feature_columns: list[str] = list(self.bundle["feature_columns"])
        self.numeric_features: list[str] = list(self.bundle.get("numeric_features", []))
        self.categorical_features: list[str] = list(self.bundle.get("categorical_features", []))

        self.metadata: dict[str, Any] = {}
        if config_path is not None and config_path.exists():
            try:
                self.metadata = json.loads(config_path.read_text(encoding="utf-8"))
            except Exception as exc:
                raise ModelLoadError(f"Failed to parse model config {config_path}: {exc}") from exc

        self.model_version: str = str(
            self.metadata.get("model_version", self.bundle.get("model_version", model_version))
        )

        validated_threshold = float(self.bundle.get("operating_threshold", 0.46))
        self.risk_thresholds = risk_thresholds or RiskThresholdConfig(
            medium_threshold=validated_threshold,
            high_threshold=max(0.70, round(validated_threshold + 0.20, 2)),
        )
        self.operating_threshold: float = self.risk_thresholds.medium_threshold

        try:
            self.shap_service = ShapExplanationService(bundle=self.bundle)
        except Exception as exc:
            raise ModelLoadError(f"Failed to initialize SHAP explainer: {exc}") from exc

    def classify_risk(self, probability: float) -> RiskCategory:
        """Map dropout probability to Low, Medium, or High Risk."""
        if probability >= self.risk_thresholds.high_threshold:
            return "High Risk"
        if probability >= self.risk_thresholds.medium_threshold:
            return "Medium Risk"
        return "Low Risk"

    def _validate_and_build_dataframe(
        self, records: Sequence[dict[str, Any]]
    ) -> tuple[list[StudentCourseReference], pd.DataFrame]:
        if not records:
            raise InvalidInferenceInputError("Input record list cannot be empty.")

        refs: list[StudentCourseReference] = []
        feature_rows: list[dict[str, Any]] = []
        required_set = set(self.feature_columns)

        for idx, rec in enumerate(records):
            if not isinstance(rec, dict):
                raise InvalidInferenceInputError(f"Record at index {idx} must be a dictionary.")

            course_ref = rec.get("course_reference") or rec.get("School")
            if not course_ref and rec.get("code_module") and rec.get("code_presentation"):
                course_ref = f"{rec['code_module']}-{rec['code_presentation']}"

            try:
                ref = StudentCourseReference(
                    id_student=rec.get("id_student", idx + 1),
                    course_reference=str(course_ref or "GP"),
                )
            except Exception as exc:
                raise InvalidInferenceInputError(
                    f"Record at index {idx} has invalid student/course reference: {exc}"
                ) from exc

            missing_cols = sorted(required_set - set(rec.keys()))
            if missing_cols:
                raise InvalidInferenceInputError(
                    f"Record at index {idx} is missing required features: {missing_cols}"
                )

            row: dict[str, Any] = {}
            for col in self.feature_columns:
                val = rec[col]
                if col in self.numeric_features:
                    if val is None or (isinstance(val, float) and math.isnan(val)):
                        row[col] = np.nan
                    elif isinstance(val, (int, float, np.number)) and not isinstance(val, bool):
                        if math.isinf(float(val)):
                            raise InvalidInferenceInputError(
                                f"Record {idx} feature '{col}' cannot be infinite."
                            )
                        row[col] = float(val)
                    else:
                        raise InvalidInferenceInputError(
                            f"Record {idx} numeric feature '{col}' must be a number, got {type(val).__name__}."
                        )
                else:
                    row[col] = None if val is None else str(val)

            refs.append(ref)
            feature_rows.append(row)

        return refs, pd.DataFrame(feature_rows, columns=self.feature_columns)

    def _build_prediction_output(
        self,
        ref: StudentCourseReference,
        prob: float,
        shap_row: np.ndarray,
        transformed_row: np.ndarray,
        raw_row: pd.Series,
        top_k: int,
        latency_ms: float,
    ) -> PredictionOutput:
        predicted_class: Literal[0, 1] = 1 if prob >= self.operating_threshold else 0
        risk_category = self.classify_risk(prob)

        contributions: list[ContributingFactor] = []
        for clean_name, shap_val, t_val in zip(
            self.shap_service.clean_feature_names, shap_row, transformed_row
        ):
            raw_val = raw_row[clean_name] if clean_name in raw_row.index else float(t_val)
            if isinstance(raw_val, np.generic):
                raw_val = raw_val.item()
            if isinstance(raw_val, float) and math.isnan(raw_val):
                raw_val = None
            contributions.append(
                ContributingFactor(
                    feature=clean_name,
                    display_name=_format_display_label(clean_name),
                    value=raw_val,
                    shap_value=float(shap_val),
                    direction="increases_risk" if shap_val > 0 else "decreases_risk",
                )
            )

        sorted_factors = sorted(contributions, key=lambda c: abs(c.shap_value), reverse=True)
        positive_factors = [c for c in sorted_factors if c.shap_value > 0][:top_k]
        negative_factors = [c for c in sorted_factors if c.shap_value < 0][:top_k]

        return PredictionOutput(
            student_course=ref,
            withdrawal_probability=round(float(prob), 6),
            predicted_class=predicted_class,
            risk_category=risk_category,
            operating_threshold=self.operating_threshold,
            model_version=self.model_version,
            algorithm=self.algorithm,
            top_contributing_factors=sorted_factors[:top_k],
            positive_risk_factors=positive_factors,
            negative_risk_factors=negative_factors,
            inference_time_ms=round(latency_ms, 3),
        )

    def predict_one(self, record: dict[str, Any], top_k: int = 8) -> PredictionOutput:
        """Validate, predict, and explain a single student record."""
        batch_result = self.predict_batch([record], top_k=top_k)
        return batch_result.predictions[0]

    def predict_batch(
        self, records: Sequence[dict[str, Any]], top_k: int = 8
    ) -> BatchPredictionOutput:
        """Validate, predict, and explain a batch of student records."""
        start = time.perf_counter()
        refs, features_df = self._validate_and_build_dataframe(records)

        probs = self.pipeline.predict_proba(features_df)[:, 1]
        X_transformed = self.shap_service.preprocessor.transform(features_df)
        raw_shap = self.shap_service.explainer.shap_values(X_transformed)
        shap_matrix, _ = _extract_positive_class_shap(
            raw_shap, self.shap_service.explainer.expected_value
        )

        total_ms = (time.perf_counter() - start) * 1000.0
        per_record_ms = total_ms / len(refs)

        predictions = [
            self._build_prediction_output(
                ref=ref,
                prob=float(prob),
                shap_row=shap_matrix[idx],
                transformed_row=X_transformed[idx],
                raw_row=features_df.iloc[idx],
                top_k=top_k,
                latency_ms=per_record_ms,
            )
            for idx, (ref, prob) in enumerate(zip(refs, probs))
        ]

        return BatchPredictionOutput(
            model_version=self.model_version,
            algorithm=self.algorithm,
            operating_threshold=self.operating_threshold,
            total_records=len(predictions),
            total_inference_time_ms=round(total_ms, 3),
            avg_latency_ms_per_record=round(per_record_ms, 3),
            predictions=predictions,
        )
