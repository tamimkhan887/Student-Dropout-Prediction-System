# Machine Learning Pipeline (`backend/ml/`)

Modular ML pipeline for OULAD data ingestion, feature engineering, model training, evaluation, SHAP explainability, and inference.

## Directory Layout

- `data/` — OULAD CSV loaders and dataset validation helpers.
- `preprocessing/` — Data cleaning, missing value handling, and temporal cutoff filtering.
- `features/` — Student-course behavioral, demographic, and assessment feature engineering.
- `training/` — Scikit-learn and XGBoost training pipelines and artifact serialization.
- `evaluation/` — Metrics computation (ROC-AUC, PR-AUC, F1, calibration) and model comparison.
- `explainability/` — SHAP `TreeExplainer` generation and local/global explanation formatting.
- `inference/` — Production prediction and SHAP explanation wrapper used by `backend/app/services/`.
