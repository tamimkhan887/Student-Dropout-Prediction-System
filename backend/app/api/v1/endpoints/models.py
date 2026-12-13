from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse

from app.api.v1.dependencies import require_roles
from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.schemas.model_evaluation import (
    EvaluationDatasetInfo,
    ModelEvaluationSummaryResponse,
)
from app.services.inference_provider import PROJECT_ROOT

router = APIRouter(
    prefix="/models",
    tags=["Model Evaluation"],
    dependencies=[Depends(require_roles("Admin", "Academic Staff"))],
)

ALLOWED_FIGURES: set[str] = {
    "roc_curves_comparison.png",
    "pr_curves_comparison.png",
    "calibration_curves_comparison.png",
    "confusion_matrices_comparison.png",
    "shap_summary_beeswarm.png",
    "shap_global_importance.png",
}


def _resolve_project_file(relative_or_abs: str | Path) -> Path:
    p = Path(relative_or_abs)
    if p.is_absolute():
        return p
    candidate = PROJECT_ROOT / p
    if candidate.exists():
        return candidate
    return Path.cwd() / p


def _get_models_dir(settings: Settings = Depends(get_settings)) -> Path:
    model_path = _resolve_project_file(settings.MODEL_PATH)
    return model_path.parent


def _get_figures_dir() -> Path:
    candidate = PROJECT_ROOT / "docs" / "figures"
    if candidate.exists():
        return candidate
    return Path.cwd() / "docs" / "figures"


@router.get(
    "/evaluation",
    response_model=ModelEvaluationSummaryResponse,
    summary="Get Saved Model Evaluation Report",
)
async def get_model_evaluation_report(
    models_dir: Path = Depends(_get_models_dir),
) -> ModelEvaluationSummaryResponse:
    """Load actual saved evaluation metrics, thresholds, and metadata from disk."""
    eval_path = models_dir / "evaluation_report.json"
    if not eval_path.exists():
        raise AppException(
            message="Saved evaluation report not found. Run scripts/evaluate_models.py first.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="EVALUATION_REPORT_NOT_FOUND",
        )

    eval_data = json.loads(eval_path.read_text(encoding="utf-8"))

    config_path = models_dir / "model_config.json"
    config_data = (
        json.loads(config_path.read_text(encoding="utf-8"))
        if config_path.exists()
        else {}
    )

    exp_path = models_dir / "experiment_results.json"
    exp_data = (
        json.loads(exp_path.read_text(encoding="utf-8"))
        if exp_path.exists()
        else {}
    )

    shap_path = models_dir / "global_shap_importance.json"
    shap_top: list[dict] = []
    if shap_path.exists():
        shap_data = json.loads(shap_path.read_text(encoding="utf-8"))
        shap_top = shap_data.get("global_feature_importance", [])[:10]

    splits_info = exp_data.get("splits", {})
    dataset_info = EvaluationDatasetInfo(
        cutoff_day=int(config_data.get("cutoff_day", exp_data.get("cutoff_day", 60))),
        train_rows=splits_info.get("train_rows"),
        val_rows=splits_info.get("val_rows"),
        test_set_size=int(eval_data["test_set_size"]),
        test_withdrawn_count=int(eval_data["test_withdrawn_count"]),
        test_non_withdrawn_count=int(eval_data["test_non_withdrawn_count"]),
    )

    return ModelEvaluationSummaryResponse(
        selected_final_model=str(eval_data["selected_final_model"]),
        selected_operating_threshold=float(eval_data["selected_operating_threshold"]),
        model_version=str(config_data.get("model_version", "1.0.0")),
        dataset_info=dataset_info,
        models=eval_data.get("models", {}),
        global_shap_top_features=shap_top,
    )


@router.get(
    "/figures/{figure_name}",
    summary="Get Generated Evaluation or SHAP Figure",
)
async def get_evaluation_figure(
    figure_name: str,
    figures_dir: Path = Depends(_get_figures_dir),
) -> FileResponse:
    """Serve whitelisted evaluation/SHAP PNG figures safely."""
    if figure_name not in ALLOWED_FIGURES:
        raise AppException(
            message=f"Figure '{figure_name}' is not available.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="FIGURE_NOT_FOUND",
        )
    fig_path = figures_dir / figure_name
    if not fig_path.exists():
        raise AppException(
            message=f"Figure file '{figure_name}' has not been generated yet.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="FIGURE_NOT_FOUND",
        )
    return FileResponse(fig_path, media_type="image/png")
