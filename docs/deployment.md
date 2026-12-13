# Docker Deployment Guide

**Configuration Files:**
- [docker-compose.yml](../docker-compose.yml)
- [backend/Dockerfile](../backend/Dockerfile)
- [frontend/Dockerfile](../frontend/Dockerfile)
- [.env.example](../.env.example)

---

## 1. Environment Setup

1. Copy `.env.example` to `.env` in the repository root:
   ```bash
   cp .env.example .env
   ```
2. Set a strong random secret for `JWT_SECRET_KEY` in `.env` (minimum 32 characters).
3. Ensure trained model artifacts exist in `models/` (`dropout_model.joblib`, `model_config.json`, `evaluation_report.json`) and evaluation figures exist in `docs/figures/`. Both directories are mounted read-only into the `backend` container.

---

## 2. Architecture & Networking

- **`mongodb` (`mongo:7`):** Persists application collections (`users`, `uploads`, `predictions`, `explanations`, `audit_logs`) in the `mongodb_data` Docker volume, with `mongosh` health checks.
- **`backend` (FastAPI + XGBoost + SHAP):** Multi-stage Python 3.11 image running as non-root `appuser`, waiting for `mongodb` to become healthy before starting. Connects to MongoDB over `app_network` (`mongodb://mongodb:27017`).
- **`frontend` (Next.js standalone):** Multi-stage Node 22 Alpine image running as non-root `nextjs`, waiting for `backend` health check before starting.

---

## 3. Required Docker Compose Commands

Build all service images:
```bash
docker compose build
```

Start the stack in detached mode:
```bash
docker compose up -d
```

Inspect running containers and health status:
```bash
docker compose ps
```

Follow live service logs:
```bash
docker compose logs -f
```

Stop and remove containers and networks (preserving `mongodb_data` volume):
```bash
docker compose down
```
