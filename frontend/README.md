# Frontend (`frontend/`)

Next.js + TypeScript web application for the Student Dropout Risk Prediction System.

## Responsibilities

- Provide an interactive decision-support UI for educators and advisors.
- Submit student-course feature inputs or lookups to the FastAPI backend.
- Display predicted withdrawal risk scores, risk tiers, and SHAP feature-contribution explanations.
- View prediction history retrieved from the backend.

## Conventions

- Strict TypeScript (`tsconfig.json` strict mode).
- API base URL configured via `NEXT_PUBLIC_API_BASE_URL` environment variable.
