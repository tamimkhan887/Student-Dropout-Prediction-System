# AI Capstone Project Final Report
## AI-Based Student Dropout Risk Prediction System

**Project Domain:** Educational Data Mining / Academic Decision Support  
**Technology Stack:** Next.js 16 (TypeScript), Python 3.11 + FastAPI, Scikit-learn, XGBoost, SHAP, MongoDB Atlas, Better Auth, Docker  

---

## 1. Executive Summary & Problem Solved

### 1.1 Problem Statement
Student dropout is a major challenge for secondary and higher-education institutions. By the time a student formally withdraws or fails a course, opportunities for early academic advising, tutoring, or attendance intervention have often passed. Traditional rule-based warning systems rely on static thresholds (such as a single missed exam) and fail to capture combined behavioral, attendance, and early-grade signals. Conversely, black-box machine learning models provide predictions without explaining *why* a student is flagged, making academic advisors reluctant to trust or act on them.

### 1.2 Proposed Solution
The **AI-Based Student Dropout Risk Prediction System** is a full-stack, explainable decision-support web application designed for academic staff and advisors. It enables authenticated staff to:
1. Upload student-course CSV cohorts (with strict schema and row-level validation).
2. Generate calibrated dropout risk probabilities and risk tiers (**Low Risk**, **Medium Risk**, **High Risk**) using a leakage-free machine learning pipeline.
3. Inspect **SHAP (SHapley Additive exPlanations)** attributions for every individual student prediction, highlighting both risk-increasing and protective factors in plain language.
4. Track cohort analytics and prediction history privately per staff account.

> **Ethical & Decision-Support Boundary:** All model outputs are decision-support estimates rather than deterministic judgments. Human academic review is mandatory before any student intervention.

---

## 2. System Architecture & Design Decisions

### 2.1 Modular Separation of Concerns
The system is structured as a clean monorepo separating presentation, API orchestration, ML pipelines, and persistence:
- **Frontend (`frontend/`):** Built with Next.js 16 (App Router), TypeScript, Tailwind CSS, and Recharts. Client-side API calls use typed modules (`src/lib/api/*`) with centralized error handling (`ApiClientError`), loading states, and responsive layouts.
- **Backend (`backend/app/`):** Built with Python 3.11, FastAPI, and Pydantic v2. Routes are versioned under `/api/v1` and follow a layered structure (`endpoints/` → `services/` → `database/repositories.py` → `models/documents.py`).
- **ML Engine (`backend/ml/`):** Isolated from web framework code into dedicated modules: `data/` (acquisition & EDA), `preprocessing/`, `features/`, `training/`, `evaluation/`, `explainability/`, and `inference/`.
- **Database (`MongoDB Atlas`):** Stores application entities (`uploads`, `predictions`, `explanations`, `audit_logs`) alongside Better Auth identity collections (`user`, `session`, `account`, `verification`).

### 2.2 Authentication, Route Protection & Multi-User Data Isolation
A critical architectural decision was securing both UI routes and stored prediction data:
- **Better Auth Integration:** Staff register (`/register`) and sign in (`/login`) via Better Auth (`emailAndPassword` provider backed by MongoDB).
- **Two-Layer Route Guard:** Next.js `src/proxy.ts` redirects unauthenticated requests (`307`) to `/login` at the edge, while `AppShell.tsx` verifies live session state via `useSession()` before rendering protected pages (`/`, `/upload`, `/predictions`, `/history`, `/model-performance`, `/settings`).
- **FastAPI Session Bridging:** `backend/app/api/v1/dependencies.py` validates Better Auth's `better-auth.session_token` cookie directly against MongoDB's `session` and `user` collections, while preserving Bearer JWT support for programmatic API access.
- **Per-User Data Isolation:** Every `PredictionDocument` records `owner_id` and every `UploadDocument` records `uploader`. All dashboard aggregations, prediction history queries, detail lookups, and upload result endpoints filter strictly by `current_user["user_id"]`, ensuring one staff member can never access another's datasets or student records.

---

## 3. AI & Machine Learning Workflow

### 3.1 Dataset & Target Definition
The ML pipeline uses the **Kaggle Student Dropout Analysis and Prediction Dataset** (`student dropout.csv`), containing **649 student records** and **34 columns** covering demographic, family background, study habits, absences, and early term grades (`Grade_1`, `Grade_2`, `Final_Grade`).
- **Target Variable:** `Dropped_Out` mapped to binary `1` (`True`, 100 records / `15.41%`) and `0` (`False`, 549 records / `84.59%`).
- **Leakage Prevention:** Both `Final_Grade` (end-of-term grade) and `Dropped_Out` are strictly excluded from model inputs. Only information available prior to final outcomes (`Grade_1`, `Grade_2`, study time, absences, prior failures, and support indicators) is used.
- **Fairness & Privacy Guard:** Sensitive attribute `Gender` is excluded from model features by default (`include_sensitive_features=False`).

### 3.2 Preprocessing & Feature Engineering
Data is partitioned using stratified splitting into **Training (454 rows)**, **Validation (65 rows)**, and **Held-Out Test (130 rows: 20 positive, 110 negative)**. All preprocessing (`SimpleImputer` + `StandardScaler` for numeric features; `SimpleImputer` + `OneHotEncoder(handle_unknown="ignore")` for categorical features) is fit **strictly on training data** inside a Scikit-learn `ColumnTransformer` to prevent data leakage.

Ten domain-informed engineered features were constructed alongside raw predictors:
- `grade_mean_early`: Mean of `Grade_1` and `Grade_2`.
- `grade_trend`: Trajectory `Grade_2 - Grade_1`.
- `is_failing_early`: Indicator for `grade_mean_early < 10.0`.
- `has_prior_failures`: Binary indicator for `Number_of_Failures > 0`.
- `high_absences`: Indicator for elevated absenteeism.
- `log1p_absences`: Log-transformed absence count (`log(1 + absences)`).
- `parental_edu_avg`: Mean of mother's and father's education levels.
- `total_alcohol_index`: Combined weekday and weekend alcohol consumption index.
- `support_count`: Count of school, family, and paid academic support indicators.
- `engagement_balance`: Ratio/balance between study time and social going-out frequency.

### 3.3 Model Training & Hyperparameter Tuning
Three classification families were trained and compared using class-imbalance-aware weighting (`class_weight="balanced"` / `"balanced_subsample"` / `scale_pos_weight`):
1. **Logistic Regression** (interpretable linear baseline)
2. **Random Forest Classifier** (`n_estimators=300`, `max_depth=10`, `min_samples_leaf=2`, `class_weight="balanced_subsample"`)
3. **XGBoost Classifier** (gradient boosted trees)

Operating thresholds were tuned **exclusively on the validation set** by maximizing $F_{1.5}$-score to prioritize dropout-class recall (minimizing missed at-risk students) without excessive false alarms.

---

## 4. Experimental Results & Explainability

### 4.1 Held-Out Test Set Evaluation (`N = 130`: 20 Dropped Out, 110 Retained)

| Algorithm | Validation-Tuned Threshold | ROC-AUC | PR-AUC | Recall (Dropped Out) | Precision | F1-Score | Accuracy | Brier Score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Logistic Regression** | 0.72 | 0.9277 | 0.7310 | 0.7500 | **0.6818** | **0.7143** | **0.9077** | 0.0832 |
| **Random Forest (Selected)** | 0.46 | 0.9423 | 0.8072 | 0.8500 | 0.5313 | 0.6538 | 0.8615 | 0.0730 |
| **XGBoost** | 0.20 | **0.9491** | **0.8341** | **0.9000** | 0.5806 | 0.7059 | 0.8846 | **0.0615** |

*Test-set Confusion Matrix at Tuned Threshold (`0.46`) for Selected Random Forest:* `TN = 95`, `FP = 15`, `FN = 3`, `TP = 17`.

### 4.2 Model Selection Rationale
Because the dataset is imbalanced (`15.41%` positive class), accuracy alone is misleading—a naive majority-class classifier would achieve `84.6%` accuracy with `0%` dropout recall. **Random Forest** (`model_version: 2.0.0`) was selected as the production model because it achieved the strongest validation $F_{1.5}$-score (`0.9420`), highest validation ROC-AUC (`0.9873`), and `100%` validation recall (`TP = 10`, `FN = 0`) at threshold `0.46`, while maintaining `0.9423` ROC-AUC and `85%` recall on the held-out test set.

Risk tiers in production (`DropoutInferenceService`) map predicted probabilities as:
- **Low Risk:** $p < 0.36$
- **Medium Risk:** $0.36 \le p < 0.65$
- **High Risk:** $p \ge 0.65$

### 4.3 SHAP Explainability Findings
Global SHAP analysis (`mean |SHAP value|`) across the Random Forest pipeline identified the strongest predictors of dropout risk:
1. `grade_mean_early` (`0.1249`)
2. `is_failing_early` (`0.0782`)
3. `Grade_2` (`0.0707`)
4. `Grade_1` (`0.0671`)
5. `Number_of_Failures` (`0.0211`)

For each individual prediction, the backend computes local SHAP attributions using `TreeExplainer` and returns the top positive (risk-increasing) and negative (protective) contributors to the frontend UI.

---

## 5. Verification, Testing & Limitations

### 5.1 Automated Test Coverage
- **Backend (`Pytest`):** `40 / 40` tests passing across authentication, Better Auth cookie bridging, per-user data isolation (`test_user_isolation.py`), CSV upload validation, ML preprocessing, training, evaluation, SHAP explainability, inference, and MongoDB integration.
- **Frontend (`Vitest`, `ESLint`, `Next Build`):** `6` test files (`13 / 13` tests passing) covering API client error handling, reusable UI components, Better Auth login/register forms, `AppShell` route protection, dashboard rendering, and CSV upload/prediction workflows.

### 5.2 Limitations & Future Work
1. **Dataset Size (`649` rows):** While stratified splitting and tree ensembles perform strongly (`0.9423` ROC-AUC), institutional deployment should retrain on larger, multi-semester institutional cohorts.
2. **Associational Explanations:** SHAP values quantify feature contributions to model output, not causal effects; improving a single feature does not guarantee a changed student outcome.
3. **Future Enhancements:** Scheduled drift monitoring, LMS webhook integration for automated weekly scoring, and advisor intervention outcome tracking.

### 5.3 Conclusion
The **AI-Based Student Dropout Risk Prediction System** successfully integrates a modern Next.js TypeScript frontend, a secure FastAPI + MongoDB backend with Better Auth and per-user isolation, and a rigorously evaluated, SHAP-explainable Random Forest pipeline into a practical academic early-warning tool.
