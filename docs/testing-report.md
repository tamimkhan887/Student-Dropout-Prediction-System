# Comprehensive Testing Report

**Project:** AI-Based Student Dropout Risk Prediction System  
**Date:** 2026-12-13  

---

## 1. Backend Testing (`pytest` in `backend/`)

**Command:** `python -m pytest`  
**Result:** **41 passed** across 14 test modules:

| Test Module | Coverage Area | Tests | Status |
| --- | --- | ---: | --- |
| `tests/test_health.py` | FastAPI app factory, `/api/v1/health`, OpenAPI, CORS, centralized error handlers | 5 | Passed |
| `tests/test_eda.py` | OULAD `?` sentinel detection, duplicates, `Withdrawn` consistency | 2 | Passed |
| `tests/test_preprocessing.py` | Schema validation, binary target mapping, temporal cutoff, leakage guards, group splits | 5 | Passed |
| `tests/test_feature_engineering.py` | Registration timing, sensitive attribute filtering, assessment & VLE cutoff features | 4 | Passed |
| `tests/test_training.py` | Feature separation, student-grouped splits, train-only oversampling, LR/RF/XGB training | 4 | Passed |
| `tests/test_evaluation.py` | Validation-only threshold selection ($F_{1.5}$), confusion matrix & metrics | 2 | Passed |
| `tests/test_explainability.py` | `ShapExplanationService` global importance, local positive/negative SHAP, plots | 1 | Passed |
| `tests/test_inference.py` | Model load errors, risk boundary validation, single/batch predictions, invalid inputs | 3 | Passed |
| `tests/test_database.py` | MongoDB indexes, CRUD, duplicate key errors, pagination, document validation | 4 | Passed |
| `tests/test_auth.py` | Staff registration, login, `/auth/me`, logout revocation, RBAC, rate limiting | 3 | Passed |
| `tests/test_dashboard.py` | Dashboard auth, empty/populated aggregations, course filtering | 2 | Passed |
| `tests/test_uploads.py` | Upload auth, invalid/empty CSV rejection, partial CSV row errors, batch results | 3 | Passed |
| `tests/test_predictions.py` | Single prediction, history search/filters, SHAP detail, `404` handling | 1 | Passed |
| `tests/test_model_evaluation_api.py` | Saved evaluation report API, whitelisted PNG figure serving, `404` guard | 1 | Passed |
| `tests/test_e2e_workflow.py` | Full 10-step E2E staff workflow (register → login → dashboard → valid/invalid CSV → predict → SHAP → history → evaluation → logout) | 1 | Passed |

> **Database Test Note:** Because Docker Desktop's daemon was not running locally, MongoDB integration tests ran against `mongomock-motor` (`AsyncMongoMockClient`) with full index creation and Pydantic document validation.

---

## 2. Frontend Testing (`vitest` in `frontend/`)

**Command:** `npm test` (`vitest run`)  
**Result:** **4 test files passed, 8 tests passed**:

| Test File | Coverage Area | Tests | Status |
| --- | --- | ---: | --- |
| `src/__tests__/components.test.tsx` | `Badge`, `StatCard`, `LoadingState`, `EmptyState`, `ErrorAlert`, `DataTable` | 3 | Passed |
| `src/__tests__/api-client.test.ts` | FastAPI `ErrorResponse` parsing (`ApiClientError`) & network error handling | 2 | Passed |
| `src/__tests__/dashboard-and-login.test.tsx` | `401` sign-in prompt, login form submission, authenticated dashboard rendering | 1 | Passed |
| `src/__tests__/upload-and-prediction.test.tsx` | CSV file selection, validation error table, SHAP detail rendering & `404` state | 2 | Passed |

---

## 3. Quality, Type & Security Checks

| Check | Command | Outcome |
| --- | --- | --- |
| **TypeScript Type Check** | `npx tsc --noEmit` (in `frontend/`) | Passed (0 errors) |
| **Frontend Linting** | `npm run lint` (`eslint` in `frontend/`) | Passed (0 errors, 0 warnings) |
| **Frontend Production Build** | `npm run build` (`next build`) | Passed (all routes compiled) |
| **Python Linting** | `python -m ruff check --config backend/pyproject.toml backend scripts` | Passed (`All checks passed!`) |
| **Security & Leakage Checks** | Verified `bcrypt` password hashing, `password_hash` stripped from API responses, RBAC on all protected endpoints, `.env` gitignored, and `final_result` / `date_unregistration` excluded from ML features | Passed |

---

## 4. Issues Discovered & Fixed During Testing

1. **Cross-Test Rate-Limiter State Leakage:** Running the full 41-test backend suite triggered `429 RATE_LIMIT_EXCEEDED` in `test_uploads.py` because `TestClient` shares `"testclient"` as client host across tests. **Fix:** Added an `autouse=True` fixture in `backend/tests/conftest.py` resetting `auth_rate_limiter` and `token_revocation_store` between tests without weakening rate-limit assertions in `test_auth.py`.
2. **Next.js 16 Cache Components `<Suspense>` Requirement:** `next build` flagged `usePathname()` / `useParams()` on `/predictions/[id]`. **Fix:** Wrapped `AppShell` in `layout.tsx` and `PredictionDetailContent` in `predictions/[id]/page.tsx` with `<Suspense>` boundaries.
3. **Frontend Test Peer Dependency (`@testing-library/dom`):** Vitest reported missing `@testing-library/dom` when installing with `--legacy-peer-deps`. **Fix:** Installed `@testing-library/dom` as a devDependency.
4. **Python Import Ordering & Unused Loop Variable:** `ruff check` flagged unsorted imports and an unused `idx` variable in `shap_explainer.py`. **Fix:** Added `backend/pyproject.toml`, formatted imports, and removed the unused variable.
