# System Architecture

## 1. High-Level Overview

The **AI-Based Student Dropout Risk Prediction System** follows a modular three-tier architecture separating presentation (`frontend/`), REST API & persistence (`backend/app/`), and the machine learning pipeline (`backend/ml/`):

```text
┌────────────────────────┐      HTTPS / REST (/api/v1)      ┌──────────────────────────────┐
│   Next.js Frontend     │ ───────────────────────────────▶ │     FastAPI Backend          │
│  (TypeScript, Recharts)│ ◀─────────────────────────────── │  (Auth, RBAC, Validation)    │
└────────────────────────┘      JSON + HttpOnly Cookies     └──────────────┬───────────────┘
                                                                           │
                                        ┌──────────────────────────────────┴───────────────────────────┐
                                        ▼                                                              ▼
                         ┌──────────────────────────────┐                             ┌──────────────────────────────┐
                         │    ML Inference & SHAP       │                             │         MongoDB 7            │
                         │  (XGBoost + TreeExplainer)   │                             │  (users, uploads, predictions│
                         │  models/dropout_model.joblib │                             │   explanations, audit_logs)  │
                         └──────────────────────────────┘                             └──────────────────────────────┘
```

---

## 2. Layer Responsibilities

1. **Frontend (`frontend/`):**
   - Next.js App Router + TypeScript (`output: "standalone"`).
   - Responsive `AppShell` with `Sidebar`, `TopBar` (live `/api/v1/health` indicator), and reusable UI primitives (`Card`, `StatCard`, `DataTable`, `Badge`, `ErrorAlert`, `LoadingState`, `EmptyState`).
   - Recharts visualizations for the Dashboard, SHAP diverging bar chart, and Model Performance comparison.
2. **Backend API (`backend/app/`):**
   - `core/`: `pydantic-settings` configuration, structured JSON logging, centralized exception handlers, `bcrypt` + JWT session management, and sliding-window rate limiting.
   - `api/v1/`: Versioned REST endpoints (`health`, `auth`, `admin`, `dashboard`, `uploads`, `predictions`, `models`).
   - `services/`: Business logic orchestrating CSV validation, batch/single ML inference, dashboard aggregation, and MongoDB persistence.
   - `database/` & `models/`: Motor AsyncIO connection manager, index initialization, Pydantic document schemas, and paginated repositories.
3. **Machine Learning (`backend/ml/`):**
   - `data/`: Official OULAD acquisition and EDA.
   - `preprocessing/`: Schema validation, `?` sentinel handling, temporal cutoff filtering (`cutoff_day = 60`), and student-grouped splitting.
   - `features/`: Registration, assessment, and VLE engagement feature engineering (`include_sensitive_features=False`).
   - `training/` & `evaluation/`: Logistic Regression, Random Forest, and XGBoost training, $F_{1.5}$ validation threshold selection, and held-out test evaluation.
   - `explainability/` & `inference/`: `ShapExplanationService` and `DropoutInferenceService`.
