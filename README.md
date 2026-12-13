# AI-Based Student Dropout Risk Prediction System

A full-stack, explainable academic decision-support application that predicts student-course withdrawal risk on the Open University Learning Analytics Dataset (OULAD) and explains individual predictions using **SHAP (SHapley Additive exPlanations)**.

> **Decision-Support Notice:** Predictions are decision-support estimates, not definitive judgments about a student's academic future. Human review is required.

---

## 1. Problem Statement & Objectives

Student withdrawal in higher education and online courses often occurs silently after declining Virtual Learning Environment (VLE) engagement and missed early assessments. Identifying at-risk student-course enrollments early—without relying on black-box scores or sensitive demographic attributes—enables timely, supportive advisor outreach.

**Project Objectives:**
- Build an end-to-end, leakage-free early-warning ML pipeline (`cutoff_day = 60`) on OULAD.
- Compare Logistic Regression, Random Forest, and XGBoost with validation-tuned operating thresholds prioritizing withdrawal-class recall.
- Provide transparent local and global SHAP explanations understandable by academic staff.
- Deliver a secure, containerized web application (Next.js + FastAPI + MongoDB) with RBAC, CSV batch scoring, prediction history, and audit logging.

---

## 2. Key Features

- **Analytics Dashboard:** Live KPIs, risk/probability distributions, academic performance & VLE engagement summaries, course/date filters, and recent activity.
- **CSV Batch Upload & Scoring:** File/schema/row validation supporting partially invalid CSVs, upload progress tracking, row-level error reporting, and batch ML + SHAP scoring.
- **Individual Predictions & SHAP Explanations:** Risk probability, risk tier (`Low Risk` `< 0.36`, `Medium Risk` `0.36–0.65`, `High Risk` `>= 0.65`), diverging SHAP chart, and positive/negative contributing factors.
- **Prediction History:** Search by student reference, filter by risk tier/course/date, and paginate historical records.
- **Model Performance Reporting:** Offline held-out test comparison, confusion matrices, ROC/PR curves, and why accuracy alone is insufficient.
- **Security & RBAC:** `bcrypt` password hashing, JWT `HttpOnly` cookie sessions with logout revocation, `Admin` vs `Academic Staff` authorization, rate limiting, and append-only audit logs.

---

## 3. Technology Stack

- **Frontend:** Next.js 16 (App Router), TypeScript, Tailwind CSS, Recharts, Vitest
- **Backend:** Python 3.11, FastAPI, Pydantic v2, Uvicorn, Pytest
- **Machine Learning & XAI:** Scikit-learn, XGBoost 2.1, SHAP 0.51, Pandas, NumPy
- **Database:** MongoDB 7 (Motor AsyncIO)
- **Deployment:** Docker & Docker Compose

---

## 4. System Architecture & Repository Structure

See [docs/system-architecture.md](docs/system-architecture.md) for the full architecture diagram.

```text
Student_Dropout_Risk_Prediction_System/
├── frontend/                  # Next.js + TypeScript web app & Dockerfile
├── backend/
│   ├── app/                   # FastAPI (api, core, models, schemas, services, database)
│   ├── ml/                    # ML pipeline (data, preprocessing, features, training, evaluation, explainability, inference)
│   ├── tests/                 # Pytest unit, integration & E2E tests (41 tests)
│   ├── Dockerfile
│   └── requirements.txt
├── data/
│   ├── raw/                   # Original OULAD CSVs (gitignored)
│   └── processed/             # Engineered datasets & summaries (gitignored)
├── models/                    # Trained .joblib models & JSON reports (gitignored)
├── docs/                      # Complete technical documentation & EDA/eval/SHAP figures
├── scripts/                   # CLI runners (EDA, preprocessing, features, training, eval, SHAP, benchmark)
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 5. Dataset & Machine Learning Methodology

- **Dataset:** Open University Learning Analytics Dataset (OULAD) — 7 tables (`32,593` student-course enrollments across `28,785` unique students; `10,655,280` raw VLE rows).
- **Binary Target Mapping:** `Withdrawn` (`10,156`; `31.16%`) → `1`; `Pass` (`12,361`) + `Fail` (`7,052`) + `Distinction` (`3,024`) = `22,437` (`68.84%`) → `0`.
- **Leakage Prevention:** `final_result` and `date_unregistration` are strictly excluded; VLE and assessment features are windowed to `date <= 60`; splits are grouped by `id_student` (`22,828` train / `3,294` val / `6,471` test); `ColumnTransformer` is fit on training data only; sensitive/proxy attributes (`gender`, `disability`, `region`, `imd_band`) are excluded by default.

### Held-Out Test Set Model Comparison (Validation-Tuned Thresholds, N = 6,471)

| Model | Threshold | ROC-AUC | PR-AUC | Recall (Withdrawn) | Precision | F1-Score | Accuracy | Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Logistic Regression** | 0.36 | 0.8713 | 0.7927 | 0.8189 | 0.5981 | 0.6913 | 0.7790 | 0.1364 |
| **Random Forest** | 0.24 | 0.8761 | 0.8023 | 0.8123 | 0.6193 | 0.7028 | 0.7925 | **0.1178** |
| **XGBoost (Selected)** | 0.36 | **0.8763** | **0.8065** | **0.8220** | 0.5985 | 0.6927 | 0.7796 | 0.1308 |

- **SHAP Global Top Drivers (`mean |SHAP|`):** `last_active_day` (`0.8079`), `weighted_mean_score` (`0.2373`), `assessment_completion_rate` (`0.2136`), `studied_credits` (`0.1819`), `eligible_assessments_count` (`0.1749`).

---

## 6. Database Design & API Summary

- **MongoDB Collections:** `users`, `uploads`, `predictions`, `explanations`, `audit_logs` ([docs/database-design.md](docs/database-design.md)).
- **Key API Endpoints (`/api/v1`):**
  - `GET /health` — Service status & version
  - `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`
  - `GET /admin/users`, `POST /admin/users`, `PATCH /admin/users/{user_id}/status`, `GET /admin/audit-logs`
  - `GET /dashboard/summary` — Live MongoDB analytics & filters
  - `POST /uploads`, `GET /uploads/{upload_id}`, `GET /uploads/{upload_id}/results`, `GET /uploads/template/columns`
  - `POST /predictions/predict`, `GET /predictions`, `GET /predictions/{prediction_id}`
  - `GET /models/evaluation`, `GET /models/figures/{figure_name}`

Full reference: [docs/api-documentation.md](docs/api-documentation.md).

---

## 7. Setup, Training Reproduction & Sample CSV

### Environment Setup
```powershell
copy .env.example .env
# Edit .env and set a strong JWT_SECRET_KEY (32+ characters)
```

### Reproducing ML Pipeline & Training
```powershell
cd backend
pip install -r requirements.txt
cd ..
python scripts/run_eda.py
python scripts/run_preprocessing.py
python scripts/run_feature_engineering.py
python scripts/train_models.py
python scripts/evaluate_models.py
python scripts/generate_shap.py
```

### Sample CSV Format (Batch Upload)
Use `GET /api/v1/uploads/template/columns` (or the "CSV Header Template" button in `/upload`) for the exact 51 required columns. Example header prefix:
```csv
id_student,code_module,code_presentation,presentation_semester,highest_education,age_band,num_of_prev_attempts,studied_credits,date_registration,...
9001,AAA,2014J,J,A Level or Equivalent,0-35,0,60,-20,...
```

### Docker Compose Deployment
```bash
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f
docker compose down
```

---

## 8. Generated Analytical Figures & Screenshots

Generated evaluation and explainability figures from actual test/validation runs:
- [ROC Curves Comparison](docs/figures/roc_curves_comparison.png)
- [Precision-Recall Curves Comparison](docs/figures/pr_curves_comparison.png)
- [SHAP Summary Beeswarm Plot](docs/figures/shap_summary_beeswarm.png)
- [Global Feature Importance](docs/figures/shap_global_importance.png)

*(Live UI screenshots are omitted until captured from a running Docker/local browser session; no synthetic screenshots are fabricated.)*

---

## 9. Documentation Index

1. [System Architecture](docs/system-architecture.md)
2. [Dataset Analysis (EDA)](docs/dataset-analysis.md)
3. [Data Preprocessing](docs/data-preprocessing.md)
4. [Feature Engineering](docs/feature-engineering.md)
5. [Model Training](docs/model-training.md)
6. [Model Evaluation Report](docs/model-evaluation-report.md)
7. [SHAP Explainability](docs/shap-explainability.md)
8. [Database Design](docs/database-design.md)
9. [API Documentation](docs/api-documentation.md)
10. [Security and Privacy](docs/security-and-privacy.md)
11. [Testing Report](docs/testing-report.md)
12. [Deployment Guide](docs/deployment-guide.md)
13. [Limitations and Future Work](docs/limitations-and-future-work.md)
14. [AI-Use Disclosure](docs/ai-use-disclosure.md)
