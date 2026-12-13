# Backend (`backend/`)

Python + FastAPI service exposing REST endpoints for dropout risk prediction, SHAP explanations, and prediction history persistence in MongoDB.

## Directory Layout

- `app/api/` — FastAPI route handlers and API router registration.
- `app/core/` — Application settings (via `pydantic-settings`), logging setup, and lifecycle configuration.
- `app/models/` — Domain and database document representations.
- `app/schemas/` — Pydantic request/response schemas for API validation.
- `app/services/` — Business logic orchestrating ML inference and database persistence.
- `app/database/` — MongoDB client connection and repository helpers.
- `app/utils/` — Shared pure helper utilities.
- `ml/` — Machine learning pipeline (see [ml/README.md](ml/README.md)).
- `tests/` — `pytest` unit and integration tests for API and ML modules.
- `requirements.txt` — Python dependencies.
