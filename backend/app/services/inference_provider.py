from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from ml.inference.predictor import DropoutInferenceService

from app.core.config import Settings, get_settings

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _resolve_path(raw_path: str) -> Path:
    path = Path(raw_path)
    if path.is_absolute():
        return path
    candidate = PROJECT_ROOT / path
    if candidate.exists():
        return candidate
    return Path.cwd() / path


@lru_cache(maxsize=1)
def _load_cached_service(model_path_str: str, config_path_str: str) -> DropoutInferenceService:
    model_path = _resolve_path(model_path_str)
    config_path = _resolve_path(config_path_str)
    return DropoutInferenceService(
        model_path=model_path,
        config_path=config_path if config_path.exists() else None,
    )


def get_inference_service(settings: Settings | None = None) -> DropoutInferenceService:
    """Return a cached DropoutInferenceService instance."""
    cfg = settings or get_settings()
    return _load_cached_service(cfg.MODEL_PATH, cfg.MODEL_CONFIG_PATH)
