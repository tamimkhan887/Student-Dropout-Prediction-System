# Authentication & Role-Based Authorization Security Documentation

**Modules:**
- [security.py](../backend/app/core/security.py)
- [rate_limit.py](../backend/app/core/rate_limit.py)
- [dependencies.py](../backend/app/api/v1/dependencies.py)
- [auth.py](../backend/app/api/v1/endpoints/auth.py)
- [admin.py](../backend/app/api/v1/endpoints/admin.py)

---

## 1. Password Security & Secrets

- **Password Hashing:** All passwords are hashed with **bcrypt** (`bcrypt.gensalt(rounds=12)`) before persistence in MongoDB. Plain-text passwords are never stored or logged.
- **Secrets Management:** `JWT_SECRET_KEY`, `JWT_ALGORITHM`, and `JWT_EXPIRE_MINUTES` are loaded from environment variables (`.env`). Production startup rejects insecure default secrets.
- **Response Sanitization:** `password_hash` is stripped via `sanitize_user()` on every API response (`/auth/register`, `/auth/login`, `/auth/me`, `/admin/users`).

---

## 2. Session Management & Logout

- **Signed JWT Sessions:** Successful login issues a signed `HS256` JWT containing `sub` (`user_id`), `role`, `jti` (unique session ID), `iat`, and `exp`, delivered both in the JSON response and as an `HttpOnly`, `SameSite=Lax` cookie (`Secure` in production).
- **Server-Side Revocation on Logout:** `POST /api/v1/auth/logout` records the token's `jti` in `TokenRevocationStore` until its expiration and clears the session cookie, immediately invalidating the token.

---

## 3. Role-Based Access Control (RBAC)

Two roles are supported:
- **`Admin`:** Full administrative access (`/api/v1/admin/users`, status management, `/api/v1/admin/audit-logs`) plus staff capabilities.
- **`Academic Staff`:** Access to dashboard, CSV uploads, predictions, SHAP explanations, and prediction history. Self-registration (`POST /api/v1/auth/register`) always assigns `Academic Staff` to prevent privilege escalation.

Account status (`active`, `inactive`, `suspended`) is checked on every authenticated request via `get_current_user()`.

---

## 4. Rate Limiting & Audit Logging

- **Rate Limiting:** Sensitive auth endpoints (`POST /api/v1/auth/login`, `POST /api/v1/auth/register`) are protected by a sliding-window rate limiter (`AUTH_RATE_LIMIT_REQUESTS` per `AUTH_RATE_LIMIT_WINDOW_SECONDS`), returning `429 Too Many Requests` on abuse.
- **Audit Trail:** Registration, login, logout, admin user creation, and status changes are recorded in MongoDB's `audit_logs` collection without logging credentials or tokens.
