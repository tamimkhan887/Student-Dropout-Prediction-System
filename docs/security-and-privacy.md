# Security and Privacy Documentation

> See also the detailed 15-point checklist in [security-and-privacy-review.md](security-and-privacy-review.md).

## 1. Authentication, Passwords & RBAC

- **Password Hashing:** `bcrypt` (`gensalt(rounds=12)`); plain-text passwords are never stored or logged.
- **Sessions:** Signed `HS256` JWTs with `HttpOnly`, `SameSite=Lax` cookies (`Secure` in production) and server-side `jti` revocation on `POST /api/v1/auth/logout`.
- **RBAC:** `Admin` (user management, audit logs, staff capabilities) and `Academic Staff` (dashboard, CSV uploads, predictions, SHAP explanations, history, model performance). Self-registration always assigns `Academic Staff`.
- **Rate Limiting:** Sliding-window rate limiter on `/api/v1/auth/login` and `/api/v1/auth/register`.

---

## 2. Input, Upload & Error Hardening

- CSV uploads enforce `.csv` extension, MIME allowlist, UTF-8 encoding, `10 MB` max size, `10,000` max rows, sanitized filenames, and in-memory parsing.
- `CORSMiddleware` restricts origins (`CORS_ORIGINS`), methods (`GET`, `POST`, `PATCH`, `DELETE`, `OPTIONS`), and headers (`Authorization`, `Content-Type`).
- Unhandled exceptions return generic `500` JSON responses without stack traces.

---

## 3. Privacy & Data Minimization

- MongoDB stores only de-identified `student_reference`, `course_reference`, predictions, and SHAP contributions.
- Sensitive attributes (`gender`, `disability`, `region`, `imd_band`) and raw OULAD CSVs are excluded from MongoDB and default ML inputs.
- **Regulatory Note:** Formal compliance (GDPR, FERPA, UK DPA) is not claimed and requires an institutional DPIA before production deployment.
