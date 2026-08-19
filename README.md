# Tender Workspace - Person 2 Implementation

This repository implements the user-facing Tender Workspace owned by Person 2.
It includes tender creation, overview metrics, requirements, required documents,
deadlines, bid documents, assignments, issues, compliance results, submission
readiness, source references, and Excel export.

Person 1 connects through two integration endpoints:

- `POST /api/integrations/person1/extraction`
- `POST /api/integrations/person1/compliance`

## Architecture

```text
React UI -> FastAPI REST API -> SQLite
                    ^
                    |
           Person 1 integration API
```

SQLite keeps the prototype easy to run. Change `DATABASE_URL` to PostgreSQL for
deployment without changing the API or frontend.

## Quick start

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The seeded demo tender has ID `1`.

## Docker

```bash
docker compose up --build
```

Open `http://localhost:5173`.

## Development order

1. Shared models and workspace summary endpoint
2. Requirements and assignment updates
3. Required-document and bid-document workspaces
4. Deadline and issue tracking
5. Compliance dashboard and submission readiness
6. Source viewer and Excel export
7. Person 1 extraction/compliance ingestion

See `docs/person-2-implementation.md` for module-level responsibilities and API
examples.
