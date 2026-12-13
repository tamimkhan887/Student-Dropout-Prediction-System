# AI-Use Disclosure

This academic project (**AI-Based Student Dropout Risk Prediction System**) was developed with AI-assisted software engineering support alongside human architectural direction, verification, and academic oversight.

## Scope of AI Assistance

- **Code & Architecture Scaffolding:** AI assistance was used to draft modular FastAPI endpoints, Next.js/TypeScript components, Pydantic schemas, Dockerfiles, and Pytest/Vitest test suites following explicit engineering specifications.
- **Documentation Drafting:** Technical documentation and markdown reports were structured with AI assistance and grounded strictly in observed codebase implementations, dataset statistics, and executed test/evaluation outputs.

## Human Verification & Academic Integrity

- All ML experiments, dataset inspections, preprocessing pipelines, model evaluations, and test suites were executed directly in the workspace environment, and all reported metrics come from actual tool outputs (`models/evaluation_report.json`, `data/processed/eda_summary.json`, `pytest`, `vitest`, `next build`).
- **Decision-Support Boundary:** The predictive system itself uses XGBoost and SHAP strictly as an assistive early-warning tool for academic staff; human review is required for all student interventions.
