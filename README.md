# AI-Based Student Dropout Risk Prediction System

A full-stack, explainable academic decision-support web application that predicts student dropout risk and explains every prediction using **SHAP (SHapley Additive exPlanations)**.

> **Decision-Support Notice:** Predictions are decision-support estimates, not definitive judgments about a student's academic future. Human academic review is required.

---

## 1. Problem Statement & Objectives

Student dropout often develops gradually through early academic struggles, prior course failures, and absenteeism. Identifying at-risk students early—without relying on opaque black-box scores or sensitive demographic attributes—enables timely, supportive advisor intervention.

**Project Objectives:**
- Build an end-to-end, leakage-free ML pipeline on the Kaggle Student Dropout Analysis & Prediction dataset (`student dropout.csv`, 649 student records).
- Compare **Logistic Regression**, **Random Forest**, and **XGBoost** with validation-tuned operating thresholds prioritizing dropout-class recall.
- Provide transparent local and global **SHAP** explanations understandable by academic staff.
- Deliver a secure, multi-user web application (**Next.js + FastAPI + MongoDB + Better Auth**) with **per-user data isolation** so each staff account manages its own datasets, predictions, and history privately.

---

## 2. Key Features

- **Better Auth Authentication & Multi-User Isolation:** Email/password registration and login (`/register`, `/login`) backed by MongoDB via Better Auth, Next.js route protection (`proxy.ts` + `AppShell`), and FastAPI session bridging. Every user's uploads, predictions, dashboard KPIs, and history are strictly isolated by `owner_id`.
- **Analytics Dashboard:** Live KPIs (Total Analyzed, High/Medium/Low Risk counts), risk & probability distributions, academic performance & engagement summaries, course/date filters, and recent prediction activity.
- **CSV Batch Upload & Scoring:** File/schema/row validation supporting partially invalid CSVs, row-level error reporting, downloadable CSV header template, and batch ML + SHAP scoring.
- **Individual Predictions & SHAP Explanations:** Dropout probability, configurable risk tier (`Low Risk` `< 0.36`, `Medium Risk` `0.36–0.65`, `High Risk` `>= 0.65`), and top positive/negative SHAP risk drivers.
- **Prediction History:** Search by student ID, filter by risk category/course/date, and paginate historical records.
- **Model Performance Reporting:** Held-out test-set comparison (`N = 130`), confusion matrices, ROC/PR/calibration curves, and explainability plots.

---

## 3. Technology Stack

- **Frontend:** Next.js 16 (App Router), TypeScript, Tailwind CSS, Recharts, Better Auth, Vitest
- **Backend:** Python 3.11, FastAPI, Pydantic v2, Uvicorn, Pytest
- **Machine Learning & XAI:** Scikit-learn, XGBoost, SHAP, Pandas, NumPy, Joblib
- **Database:** MongoDB (Motor AsyncIO + Node.js MongoDB Driver for Better Auth)
- **Deployment:** Docker & Docker Compose, Vercel (Frontend), Render/Railway (Backend)

---

## 4. System Architecture & Repository Structure

See [docs/system-architecture.md](docs/system-architecture.md) for the architecture details.

```text
Student_Dropout_Prediction_System/
├── frontend/                  # Next.js + TypeScript web app, Better Auth & Dockerfile
├── backend/
│   ├── app/                   # FastAPI (api, core, models, schemas, services, database)
│   ├── ml/                    # ML pipeline (data, preprocessing, features, training, evaluation, explainability, inference)
│   ├── tests/                 # Pytest unit, integration, isolation & E2E tests (40 tests)
│   ├── Dockerfile
│   └── requirements.txt
├── data/
│   ├── raw/                   # Raw dataset CSV (gitignored)
│   └── processed/             # Cleaned & engineered datasets (gitignored)
├── models/                    # Trained .joblib models, config, evaluation & SHAP JSONs
├── docs/                      # Technical documentation, Final Report & evaluation figures
├── scripts/                   # CLI runners (EDA, preprocessing, features, training, eval, SHAP)
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 5. Dataset & Machine Learning Methodology

- **Dataset:** Kaggle Student Dropout Analysis and Prediction Dataset (`student dropout.csv` — `649` student records, `34` original columns).
- **Binary Target Mapping:** `Dropped_Out = True` (`100` records; `15.41%`) → `1`; `Dropped_Out = False` (`549` records; `84.59%`) → `0`.
- **Leakage Prevention:** `Final_Grade` and `Dropped_Out` are strictly excluded from input features; sensitive attributes (`Gender`) are excluded by default; stratified splits (`454` train / `65` validation / `130` test); `ColumnTransformer` fit on training data only.
- **Engineered Features:** `grade_mean_early`, `grade_trend`, `is_failing_early`, `has_prior_failures`, `high_absences`, `parental_edu_avg`, `total_alcohol_index`, `support_count`, `engagement_balance`, `log1p_absences`.

### Held-Out Test Set Model Comparison (N = 130, 20 Dropped Out / 110 Retained)

| Model | Val-Tuned Threshold | ROC-AUC | PR-AUC | Recall (Tuned) | Precision (Tuned) | F1-Score (Tuned) | Accuracy (Tuned) | Brier Score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Logistic Regression** | 0.72 | 0.9277 | 0.7310 | 0.7500 | **0.6818** | **0.7143** | **0.9077** | 0.0832 |
| **Random Forest (Selected)** | 0.46 | 0.9423 | 0.8072 | 0.8500 | 0.5313 | 0.6538 | 0.8615 | 0.0730 |
| **XGBoost** | 0.20 | **0.9491** | **0.8341** | **0.9000** | 0.5806 | 0.7059 | 0.8846 | **0.0615** |

*Selection Rationale:* **Random Forest** (`model_version: 2.0.0`) achieved the highest validation $F_{1.5}$-score (`0.9420`) and validation ROC-AUC (`0.9873`) with `100%` validation recall at threshold `0.46`, and achieved `0.9423` ROC-AUC / `85%` recall on the held-out test set.

- **SHAP Global Top Drivers (`mean |SHAP|`):** `grade_mean_early` (`0.1249`), `is_failing_early` (`0.0782`), `Grade_2` (`0.0707`), `Grade_1` (`0.0671`), `Number_of_Failures` (`0.0211`).

---

## 6. Database Design & API Summary

- **MongoDB Collections:**
  - Better Auth: `user`, `session`, `account`, `verification`
  - Application: `users`, `uploads`, `predictions` (with `owner_id`), `explanations`, `audit_logs`
- **Key API Endpoints (`/api/v1`):**
  - `GET /health` — Service status & version
  - `POST /api/auth/sign-up/email`, `POST /api/auth/sign-in/email`, `POST /api/auth/sign-out` (Next.js Better Auth)
  - `GET /api/v1/auth/me` — Active authenticated staff profile
  - `GET /api/v1/dashboard/summary` — Per-user MongoDB analytics & filters
  - `POST /api/v1/uploads`, `GET /api/v1/uploads/{upload_id}`, `GET /api/v1/uploads/{upload_id}/results`, `GET /api/v1/uploads/template/columns`
  - `POST /api/v1/predictions/predict`, `GET /api/v1/predictions`, `GET /api/v1/predictions/{prediction_id}`
  - `GET /api/v1/models/evaluation`, `GET /api/v1/models/figures/{figure_name}`

---

## 7. Setup, Training Reproduction & Sample CSV

### Environment Setup
```powershell
copy .env.example .env
# Configure MONGODB_URI, MONGODB_DB_NAME, JWT_SECRET_KEY, BETTER_AUTH_SECRET, BETTER_AUTH_URL
```

### Running Locally
**Backend:**
```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Frontend:**
```powershell
cd frontend
npm install --legacy-peer-deps
npm run build
npm start -- -p 3000
```

### Reproducing ML Pipeline & Training
```powershell
python scripts/run_eda.py
python scripts/run_preprocessing.py
python scripts/run_feature_engineering.py
python scripts/train_models.py
python scripts/evaluate_models.py
python scripts/generate_shap.py
```

### Sample CSV Format (Batch Upload)
Use `GET /api/v1/uploads/template/columns` (or the **CSV Header Template** button on `/upload`) for all 33 required input columns:
```csv
id_student,School,Gender,Age,Address,Family_Size,Parental_Status,Mother_Education,Father_Education,Mother_Job,Father_Job,Reason_for_Choosing_School,Guardian,Travel_Time,Study_Time,Number_of_Failures,School_Support,Family_Support,Extra_Paid_Class,Extra_Curricular_Activities,Attended_Nursery,Wants_Higher_Education,Internet_Access,In_Relationship,Family_Relationship,Free_Time,Going_Out,Weekend_Alcohol_Consumption,Weekday_Alcohol_Consumption,Health_Status,Number_of_Absences,Grade_1,Grade_2
1001,GP,F,17,U,GT3,T,3,3,teacher,services,course,mother,1,3,0,no,yes,no,yes,yes,yes,yes,no,4,3,2,1,1,4,2,14,15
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

## 8. Generated Analytical Figures

Evaluation and explainability figures generated directly from the trained pipeline:
- [ROC Curves Comparison](docs/figures/roc_curves_comparison.png)
- [Precision-Recall Curves Comparison](docs/figures/pr_curves_comparison.png)
- [Confusion Matrices Comparison](docs/figures/confusion_matrices_comparison.png)
- [Calibration Curves Comparison](docs/figures/calibration_curves_comparison.png)
- [SHAP Summary Beeswarm Plot](docs/figures/shap_summary_beeswarm.png)
- [Global Feature Importance](docs/figures/shap_global_importance.png)

---

## 9. Documentation Index

1. [Capstone Final Report (3–5 Pages)](docs/final-report.md)
2. [System Architecture](docs/system-architecture.md)
3. [Dataset Analysis (EDA)](docs/dataset-analysis.md)
4. [Data Preprocessing](docs/data-preprocessing.md)
5. [Feature Engineering](docs/feature-engineering.md)
6. [Model Training](docs/model-training.md)
7. [Model Evaluation Report](docs/model-evaluation-report.md)
8. [SHAP Explainability](docs/shap-explainability.md)
9. [Database Design](docs/database-design.md)
10. [API Documentation](docs/api-documentation.md)
11. [Security and Privacy](docs/security-and-privacy.md)
12. [Testing Report](docs/testing-report.md)
13. [Deployment Guide](docs/deployment-guide.md)
14. [Limitations and Future Work](docs/limitations-and-future-work.md)
15. [AI-Use Disclosure](docs/ai-use-disclosure.md)
