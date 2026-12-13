# AI-Based Student Dropout Risk Prediction System

A web-based decision-support application that predicts student-course withdrawal risk on the Open University Learning Analytics Dataset (OULAD) and explains individual predictions using SHAP (SHapley Additive exPlanations).

## Technology Stack

- **Frontend:** Next.js, TypeScript
- **Backend:** Python, FastAPI, Pydantic
- **Machine Learning:** Scikit-learn, XGBoost, SHAP, Pandas, NumPy
- **Database:** MongoDB
- **Deployment:** Docker, Docker Compose
- **Version Control:** Git & GitHub

## Repository Structure

```text
Student_Dropout_Risk_Prediction_System/
├── frontend/              # Next.js (TypeScript) web application
├── backend/
│   ├── app/               # FastAPI application (API, schemas, services, DB)
│   ├── ml/                # ML pipeline (OULAD data, features, training, SHAP)
│   ├── tests/             # Backend and ML unit/integration tests
│   └── requirements.txt   # Python dependencies
├── data/
│   ├── raw/               # Raw OULAD CSV files (gitignored)
│   ├── processed/         # Processed datasets (gitignored)
│   └── README.md
├── models/                # Trained model & SHAP artifacts (gitignored)
├── docs/                  # Architecture, proposal, and API documentation
├── scripts/               # Utility and setup scripts
├── docker-compose.yml     # Multi-container orchestration
├── .env.example           # Environment variable template
├── .gitignore
└── README.md
```

## Module Documentation

- [Frontend](frontend/README.md)
- [Backend](backend/README.md)
- [Machine Learning](backend/ml/README.md)
- [Data](data/README.md)
- [Models](models/README.md)
- [Docs](docs/README.md)
- [Scripts](scripts/README.md)

## Setup

Setup and run instructions will be expanded as each implementation stage is completed.
