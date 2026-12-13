# Security and Privacy Review

**Project:** AI-Based Student Dropout Risk Prediction System  
**Review Date:** 2026-12-13  

---

## 1. Security Checklist Assessment

| # | Area | Implementation & Verification | Status |
| --- | --- | --- | --- |
| 1 | **Authentication & Authorization** | Signed `HS256` JWT sessions (`HttpOnly`, `SameSite=Lax` cookie + Bearer support), server-side `jti` revocation on logout, active account status enforcement, and `Admin` / `Academic Staff` RBAC (`require_roles`). | Verified |
| 2 | **Password Hashing** | `bcrypt` with per-password random salt (`rounds=12`) via `hash_password()` / `verify_password()`. Plain-text passwords are never stored or logged. | Verified |
| 3 | **API Endpoint Protection** | All `/dashboard/*`, `/uploads/*`, `/predictions/*`, `/models/*` routes require `Admin` or `Academic Staff`; `/admin/*` requires `Admin`; `/auth/me` and `/auth/logout` require authenticated session. Only `/health`, `/auth/register`, and `/auth/login` are public (with sliding-window rate limiting on `/auth/register` and `/auth/login`). | Verified |
| 4 | **Environment Variable Handling** | Secrets (`JWT_SECRET_KEY`, `MONGODB_URI`) loaded via `pydantic-settings` from `.env` (gitignored); production startup raises an error if insecure default `JWT_SECRET_KEY` is used. | Verified |
| 5 | **MongoDB Access Security** | Parameterized Motor/PyMongo queries (`ObjectId.is_valid()` checks, `re.escape()` on student search regex), Pydantic pre-insert document validation, and unique indexes on `users.user_id`, `users.email`, and `explanations.prediction_reference`. *Note:* Configure authenticated MongoDB credentials (`MONGODB_URI` with user/password) before production deployment. | Verified (Dev) |
| 6 | **CSV Upload Validation** | Strict `.csv` extension, MIME type allowlist, UTF-8 decoding, header presence check, required column check, and per-row type/value validation. | Verified |
| 7 | **File Size & Row Restrictions** | `MAX_UPLOAD_SIZE_BYTES = 10 MB` and `MAX_UPLOAD_ROWS = 10,000` enforced in `upload_service.py`. Empty files rejected (`400`). | Verified |
| 8 | **Malicious File Handling** | Filenames sanitized via `Path(filename).name`; CSVs parsed strictly in-memory (`io.StringIO` + `csv.DictReader`) without writing untrusted files to disk or executing content. | Verified |
| 9 | **Input Validation** | Pydantic v2 schemas validate all JSON requests, query params, and uploaded CSV cells; `DropoutInferenceService` rejects missing features, non-numeric values, and `inf`/`nan`. | Verified |
| 10 | **Sensitive Info in Logs** | Structured JSON logger records `user_id`, `upload_id`, and `error_code` only; passwords, password hashes, JWT tokens, and raw student features are never logged. | Verified |
| 11 | **CORS Configuration** | `CORSMiddleware` restricts `allow_origins` to `CORS_ORIGINS` (default `http://localhost:3000`), `allow_methods` to `["GET", "POST", "PATCH", "DELETE", "OPTIONS"]`, and `allow_headers` to `["Authorization", "Content-Type"]`. | Hardened |
| 12 | **Error Message Leakage** | Centralized `unhandled_exception_handler` returns `"An unexpected internal error occurred."` (`500`) without stack traces or internal file paths. | Verified |
| 13 | **Dependency Vulnerabilities** | `npm audit --omit=dev` (frontend production dependencies): **0 vulnerabilities**. Dev-only `vitest@3.2.7` has 3 advisories (`@vitest/mocker`, `tinypool`) addressable in a future dev-tooling upgrade. Python `pip check` reported no conflicts in project dependencies. | Verified |
| 14 | **Access to Prediction Records** | Protected by `require_roles("Admin", "Academic Staff")`; unauthenticated requests receive `401 Unauthorized`. | Verified |
| 15 | **Audit Log Integrity** | `AuditLogRepository` exposes insert and paginated read only (no update or delete methods or endpoints). | Verified |

---

## 2. Privacy & Data Minimization

- **Minimal Student Data:** MongoDB `predictions` stores only de-identified `student_reference` (`id_student`), `course_reference`, `model_version`, `predicted_probability`, `risk_category`, `prediction_timestamp`, and non-sensitive engagement/assessment `summary_metrics`.
- **Sensitive Attributes Excluded:** Protected and socioeconomic proxy attributes (`gender`, `disability`, `region`, `imd_band`) are excluded from the default ML feature pipeline (`include_sensitive_features=False`) and are not stored in MongoDB.
- **No Raw OULAD Data in MongoDB:** Raw OULAD CSVs remain in `data/raw/` (gitignored) and are never imported into MongoDB.

---

## 3. Data Retention & Governance Considerations

- **Prediction & Explanation Retention:** Institutions deploying this system should define a retention schedule (e.g., archiving or purging `predictions` and `explanations` after the academic term/retention window concludes).
- **Audit Logs:** `audit_logs` should be retained according to institutional IT security policy and backed up with write-once/restricted-access controls.
- **Revocation Store Scaling:** The current in-memory `TokenRevocationStore` and `SlidingWindowRateLimiter` are suitable for single-instance deployment; multi-worker production deployments should back both with Redis.
- **Regulatory Disclaimer:** **This review does not constitute formal legal or regulatory compliance certification (e.g., GDPR, FERPA, UK DPA).** An institutional Data Protection Impact Assessment (DPIA) and formal security audit are required prior to live student deployment.
