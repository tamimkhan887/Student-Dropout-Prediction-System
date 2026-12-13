# Production ML Inference Service Documentation

**Module:** [predictor.py](../backend/ml/inference/predictor.py)  
**Benchmark Script:** [benchmark_inference.py](../scripts/benchmark_inference.py)  
**Tests:** [test_inference.py](../backend/tests/test_inference.py)

---

## 1. Architecture & Artifact Loading

`DropoutInferenceService` loads:
- `models/dropout_model.joblib` — Serialized `Pipeline(preprocessor, classifier)`, exact `feature_columns`, `algorithm`, and validation-tuned `operating_threshold`.
- `models/model_config.json` — Model metadata, hyperparameters, and `model_version`.
- `ShapExplanationService` — Bound to the loaded `preprocessor` and `classifier` so predictions and SHAP explanations use the exact same feature transformations.

Missing or corrupted artifacts raise `ModelLoadError`. Invalid or missing input features, non-numeric values, infinite numbers, or empty batches raise `InvalidInferenceInputError`.

---

## 2. Configurable Risk Category Boundaries

Risk tiers are defined via `RiskThresholdConfig` and grounded in validation-set evaluation (`models/evaluation_report.json`):

| Risk Category | Probability Range | Grounding & Operational Meaning |
| --- | --- | --- |
| **Low Risk** | `p < 0.36` | Below the validation $F_{1.5}$-optimal operating threshold (`0.36`, Recall `79.53%`). Predicted class = `0`. |
| **Medium Risk** | `0.36 <= p < 0.65` | At or above the validated early-warning threshold (`0.36`); flagged for proactive advisor outreach. Predicted class = `1`. |
| **High Risk** | `p >= 0.65` | High-confidence withdrawal risk tier for priority academic intervention. Predicted class = `1`. |

Both `medium_threshold` and `high_threshold` are configurable via `RiskThresholdConfig(medium_threshold=..., high_threshold=...)` with strict ordering validation (`0 < medium_threshold < high_threshold < 1`).

---

## 3. Observed Performance Measurements

Measured on `models/dropout_model.joblib` (`xgboost v1.0.0`) with `data/processed/features_cutoff_60.csv`:
- **Single-record inference (`predict_one`, including SHAP):** `83.392 ms`
- **Batch inference (`predict_batch`, 100 records, vectorized):** `42.571 ms` total (`0.426 ms/record`)
