# IGsnitched

Monorepo for **IGsnitched by Jodi Braswell**.

## Structure
- `frontend/` — Next.js 14 (App Router) + Tailwind + shadcn/ui scaffold
- `backend/` — FastAPI + Uvicorn + SQLAlchemy + Alembic

## Quickstart

### Prereqs
- Node 20+
- Python 3.11+
- Git

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Environment Files
Copy `.env.example` to `.env` in each package and fill values.

### Dev URLs (defaults)
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
