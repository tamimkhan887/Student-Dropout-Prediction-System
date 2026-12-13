# FastAPI REST API Documentation (`/api/v1`)

Interactive OpenAPI documentation is available at `/docs` (Swagger UI) and `/redoc` when the backend is running.

---

## 1. Health

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Public | Returns service `status`, `service`, `version`, `environment`, and `timestamp`. |

---

## 2. Authentication (`/api/v1/auth`)

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Public (Rate-limited) | Registers a new `Academic Staff` account with bcrypt-hashed password. |
| `POST` | `/api/v1/auth/login` | Public (Rate-limited) | Authenticates email/password; returns JWT and sets `HttpOnly` cookie. |
| `POST` | `/api/v1/auth/logout` | Authenticated | Revokes current session `jti` and clears auth cookie. |
| `GET` | `/api/v1/auth/me` | Authenticated | Returns sanitized current user profile (`password_hash` excluded). |

---

## 3. Administration (`/api/v1/admin`)

| Method | Path | Role | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/admin/users` | `Admin` | Controlled creation of `Admin` or `Academic Staff` accounts. |
| `GET` | `/api/v1/admin/users` | `Admin` | Paginated list of staff accounts (sanitized). |
| `PATCH` | `/api/v1/admin/users/{user_id}/status` | `Admin` | Update account status (`active`, `inactive`, `suspended`). |
| `GET` | `/api/v1/admin/audit-logs` | `Admin` | Paginated system audit logs. |

---

## 4. Dashboard, Uploads, Predictions & Model Evaluation

| Method | Path | Role | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/dashboard/summary` | `Admin`, `Academic Staff` | Aggregated KPIs, risk/probability distributions, engagement & assessment summaries, and recent predictions (`course_reference`, `start_date`, `end_date` filters). |
| `GET` | `/api/v1/uploads/template/columns` | `Admin`, `Academic Staff` | Returns exact required CSV column names. |
| `POST` | `/api/v1/uploads` | `Admin`, `Academic Staff` | Validates CSV (`.csv`, <=10 MB, <=10,000 rows), scores valid rows with ML + SHAP, and reports row-level errors for rejected rows. |
| `GET` | `/api/v1/uploads/{upload_id}` | `Admin`, `Academic Staff` | Fetch upload metadata and processing summary. |
| `GET` | `/api/v1/uploads/{upload_id}/results` | `Admin`, `Academic Staff` | Paginated prediction & SHAP results for a specific upload. |
| `POST` | `/api/v1/predictions/predict` | `Admin`, `Academic Staff` | Score a single student-course record and persist prediction + SHAP explanation. |
| `GET` | `/api/v1/predictions` | `Admin`, `Academic Staff` | Paginated prediction history (`student_reference`, `risk_category`, `course_reference`, `start_date`, `end_date` filters). |
| `GET` | `/api/v1/predictions/{prediction_id}` | `Admin`, `Academic Staff` | Detailed prediction record with positive/negative SHAP contributors. |
| `GET` | `/api/v1/models/evaluation` | `Admin`, `Academic Staff` | Returns saved evaluation metrics, thresholds, and dataset info. |
| `GET` | `/api/v1/models/figures/{figure_name}` | `Admin`, `Academic Staff` | Serves whitelisted evaluation/SHAP PNG figures. |
