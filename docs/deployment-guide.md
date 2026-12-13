# Deployment Guide

## 1. Environment Configuration

Copy `.env.example` to `.env` in the repository root and configure:
- `JWT_SECRET_KEY`: Strong random secret (minimum 32 characters).
- `MONGODB_URI` / `MONGODB_DB_NAME`: MongoDB connection string and database name.
- `NEXT_PUBLIC_API_BASE_URL`: Backend URL reachable by the browser (`http://localhost:8000` for local/Docker).

---

## 2. Docker Compose Deployment

Ensure `models/` and `docs/figures/` contain the trained artifacts and figures, then run:

```bash
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f
```

Services:
- **Frontend (Next.js standalone):** `http://localhost:3000`
- **Backend (FastAPI + Swagger UI):** `http://localhost:8000` (`http://localhost:8000/docs`)
- **MongoDB 7:** `localhost:27017` (persisted in `mongodb_data` volume)

To stop the stack:
```bash
docker compose down
```

---

## 3. Local Development (Without Docker)

**Backend:**
```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```powershell
cd frontend
npm install
npm run dev
```
