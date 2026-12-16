# Talents Associate — AI Recruitment Platform

CV extraction, candidate management, matching, interviews and candidate-portal workflows are implemented across a FastAPI API and React frontend. LLM and embedding integrations require local configuration; they are not guaranteed to work without the configured providers.

## Structure

`backend/app/`: routes, schemas and services. `backend/alembic/`: migrations. `frontend/src/`: React views and API clients. `database/`: database materials. `docs/`: integration notes.

## Setup and run

```text
cd backend
python -m venv .venv
# Activate .venv and copy .env.example to .env
python -m pip install -r requirements.txt
alembic upgrade head
python -m uvicorn app.main:app --reload
# In another terminal, from the repository root:
cd frontend
npm ci
npm run dev
```

## Verification

API health: http://localhost:8000/api/health. Frontend: http://localhost:5173. Run `python -m pytest` from backend with PostgreSQL and environment configured, and `npm run build` from frontend.

## Current limitations

Set private JWT and PostgreSQL credentials and LLM configuration in backend/.env. Default development secrets are unsuitable for deployment. CVs contain personal data: use synthetic examples, restrict access and never commit candidate uploads.

```mermaid
flowchart LR
 Browser[React UI] --> API[FastAPI]
 API --> DB[(PostgreSQL)]
 API --> LLM[Configured LLM provider]
 API --> Embeddings[Local embedding model]
```

Detailed guides: [backend](backend/README.md), [frontend](frontend/README.md), [Outlook extraction notes](docs/outlook-cv-extraction.md).
