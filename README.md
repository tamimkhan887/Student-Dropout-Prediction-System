# AI-Based Student Dropout Risk Prediction System

A web-based decision-support application that predicts student-course withdrawal risk on the Open University Learning Analytics Dataset (OULAD) and explains individual predictions using SHAP (SHapley Additive exPlanations).

## Technology Stack

- **Frontend:** Next.js, TypeScript
- **Backend:** Python, FastAPI, Pydantic
- **Machine Learning:** Scikit-learn, XGBoost, SHAP, Pandas, NumPy
- **Database:** MongoDB
- **Deployment:** Docker, Docker Compose
- **Version Control:** Git & GitHub

## Project Structure

```text
Student_Dropout_Prediction_System/
├── frontend/          # Next.js (TypeScript) web application
├── backend/           # FastAPI REST API, Pydantic schemas, MongoDB integration
├── ml/                # OULAD preprocessing, feature engineering, training, SHAP
├── data/
│   ├── raw/           # Raw OULAD CSV files (gitignored)
│   └── processed/     # Cleaned/engineered datasets (gitignored)
├── models/            # Trained model & SHAP explainer artifacts (gitignored)
├── .env.example       # Environment variable template
└── .gitignore
```

## Setup

Setup and run instructions will be expanded as each implementation stage is completed.
