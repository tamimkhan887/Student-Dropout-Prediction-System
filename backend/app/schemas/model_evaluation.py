from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class EvaluationDatasetInfo(BaseModel):
    cutoff_day: int = 60
    train_rows: int | None = None
    val_rows: int | None = None
    test_set_size: int
    test_withdrawn_count: int
    test_non_withdrawn_count: int


class ModelEvaluationSummaryResponse(BaseModel):
    selected_final_model: str
    selected_operating_threshold: float
    model_version: str = "1.0.0"
    dataset_info: EvaluationDatasetInfo
    models: dict[str, Any] = Field(default_factory=dict)
    global_shap_top_features: list[dict[str, Any]] = Field(default_factory=list)
