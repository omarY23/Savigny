# BidReady

Workspace for preparing bids in public tenders: requirements, documents,
deadlines, clarification questions and submission readiness in one place.

The repository contains three parts:

| Folder              | What it is                                                                 |
| ------------------- | -------------------------------------------------------------------------- |
| `frontend/`         | React + Vite UI (German by default, English switch)                         |
| `tender-workspace/` | FastAPI + SQLite API that the UI talks to                                   |
| `backend/`          | Tender analysis engine: document parsing, LLM extraction, compliance checks |

```text
React UI -> tender-workspace API -> SQLite
                    ^
                    | POST /api/integrations/person1/{extraction,compliance,fields}
             backend (analysis engine)
```

## Quick start

The UI shows only data extracted from uploaded tender PDFs (no demo seed).
Three services run side by side:

```bash
# 1. Local LLM (once): https://ollama.com, then
ollama pull qwen2.5:3b

# 2. Analysis engine (extracts requirements, deadlines, forms)
cd backend
python -m venv .venv && .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8001

# 3. Workspace API (stores tenders, runs analyses via the engine)
cd tender-workspace
python -m venv .venv && .venv/Scripts/activate
pip install -r requirements.txt
ANALYSIS_URL=http://localhost:8001 uvicorn app.main:app --port 8000

# 4. Frontend
cd frontend
npm ci
npm run dev                     # http://localhost:5173
```

Create a tender in the UI and attach the tender PDF (e.g.
`backend/data/sample_tender.pdf`). The analysis runs locally and the
requirements, deadlines and forms appear when it finishes; progress is shown
under **Unterlagen**. On a CPU-only machine a full run takes several minutes;
LLM results are cached, so re-analysing the same PDF is fast.

Set `VITE_API_URL` if the workspace API is not on `http://localhost:8000/api`.

## Tests

```bash
cd tender-workspace && pytest               # workspace API
cd backend && .venv/Scripts/python -m pytest # analysis engine (no LLM needed)
cd frontend && npm run build                 # type check + production build
```

The live LLM scripts in `backend/tests` run with `python -m tests.product.test_deadlines`
etc. and need a local Ollama.

## Frontend notes

- **Language:** German is the default; the DE/EN switch in the top bar is
  remembered per browser. All UI copy lives in `frontend/src/i18n.tsx`.
- **Dates:** deadlines are shown as wall-clock times exactly as printed in the
  tender (`24.09.2026 · 12:00 Uhr`), never shifted by the browser's time zone.
- **Fonts** are self-hosted (Geist via Fontsource); no third-party font CDN.
- **Motion** uses transform/opacity only and is disabled for users who prefer
  reduced motion.

See `docs/person-2-implementation.md` for the integration contract and
`docs/design/` for the original layout mockups.
