# Lincoln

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

Run each block in a separate PowerShell terminal, starting at the repository
root. Use Python 3.12 and a Node.js version compatible with the installed Vite.

```powershell
# 1. Analysis engine (extracts requirements, deadlines, forms)
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# First setup only, if .env does not already exist:
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Set GROQ_API_KEY in backend/.env before starting.
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8001
```

```powershell
# 2. Workspace API (stores tenders, runs analyses via the engine)
cd tender-workspace
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ANALYSIS_URL = "http://localhost:8001"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

```powershell
# 3. Frontend
cd frontend
npm ci
npm run dev                     # http://localhost:5173
```

The analysis engine reads `backend/.env` when started from `backend/`.
`GROQ_ENABLED=true` and a valid `GROQ_API_KEY` create the external providers
in `app/llm/providers/api.py`. `LLM_ALLOW_EXTERNAL=true` and
`LLM_EXTERNAL_MAX_SENSITIVITY=confidential` route tender extraction and bid
compliance to Groq. Fast tasks use `openai/gpt-oss-20b`; strong tasks use
`openai/gpt-oss-120b`. Document parsing and OCR still run locally. No running
Ollama server or downloaded Ollama model is needed for this configuration.
Restart the analysis engine after changing `.env`.

Requirements have a separate purpose filter: bid submission, bidder eligibility,
solution capabilities, and contract delivery. Existing rows show "Needs
classification" until their tender PDF is analysed again. Explicit numbered
MUSS/SOLL clauses keep their original source wording and are recovered even if
the model omits them or changes their evidence quote.

The bid-document checklist excludes artifacts due after award or only on
request. Appendix IDs alone do not make documents forms, and a signature flag
requires a grounded signing instruction. Date-only events do not show an
invented midnight cutoff. After updating, restart both Python services and use
the tender PDF's **Erneut analysieren** action under **Unterlagen** to
refresh previously stored extraction results. Workspace schema additions are
applied automatically on startup and preserve existing records.

### Reset, reanalyse and review an English report

1. Restart the workspace API and analysis engine after updating the code.
   Keep `npm run dev` running and refresh the browser; select **EN**.
2. Open the tender and go to **Documents → Manage analysis**.
3. For a clean start, choose **Reset extracted data** and confirm. A report
   is saved before clearing requirements (including assignments/comments),
   extracted checklists, forms, deadlines and compliance results. Uploaded
   tender/bid PDFs, tasks and clarification questions remain; links to the
   cleared requirements are removed. Reset is unavailable during analysis.
4. Under **Tender documents**, click **Analyse again** beside the original
   tender PDF. This button is available after successful runs too. Wait for
   **Analysed**, then review **Requirements**, **Documents** and **Deadlines**.
5. Choose **Download analysis report** to export the complete current
   workspace, including source quotes, classification, evidence and checks.
   **Check again** runs the separate compliance check against uploaded bids.

Reports are saved automatically after extraction/compliance/field ingestion
and completed or failed analyses in `tender-workspace/reports/tender-<id>/`.
`latest.md` is the newest snapshot; timestamped `.md` files retain earlier
runs, including a `before-reset` snapshot. Downloading a report also saves a
fresh snapshot of the current data. Reports contain stored API values before
UI/browser translation and include records hidden by frontend filters. They
are local and excluded from Git. Set `ANALYSIS_REPORT_DIR` to change the
location; Docker stores reports at `/data/reports` in its persistent volume.

Resetting extracted data does not clear the engine's LLM cache. To request
fresh Groq responses instead of reusing cached responses, set
`LLM_CACHE_ENABLED=false` in `backend/.env`, restart the analysis engine, and
then analyse again. Restore it to `true` when finished testing.

Tender extraction now uses page context to retain table subjects, template
headings and adjacent instructions. A separate semantic review checks
requirement classifications without seeing the first pass's labels, audits
source coverage, and recovers relative timing rules. New evidence is selected
by source-unit indices and reconstructed from the original document.

Artifact review resolves identities across the document, retains signing
evidence, preserves conditional applicability and represents alternative
deliverables as one checklist obligation with several accepted choices.
Unestablished timing is shown for review rather than treated as a mandatory
bid upload. These are generic source relationships; there are no mappings
from particular tender IDs, form names, certificates or dates to answers.
Restart both Python services and reset/reanalyse to replace earlier results.
This extra review adds model requests, so analysis may take longer.

If the external API rejects generated JSON, the provider first validates it
locally and accepts only omissions covered by declared schema defaults.
Invalid enums and unknown fields are not silently mapped or discarded.
After bounded structured-output repair fails, the fast Groq provider retries
with the configured strong model. Authentication, network and unrelated
request errors do not trigger this fallback. Error logs include the schema,
HTTP status and provider error code without logging document content.

The router uses `ollama.py` for requests that do not allow external processing,
or when Groq is disabled or its key is absent. To switch document analysis back
to local inference, set `LLM_ALLOW_EXTERNAL=false`, install Ollama, and run
`ollama pull qwen2.5:3b`. `LLM_DEFAULT_PROVIDER` is currently unused by the router;
changing it alone does not switch providers.

Health checks: `http://localhost:8001/health` and
`http://localhost:8000/health`. API docs: `http://localhost:8001/docs` and
`http://localhost:8000/docs`.

Create a tender in the UI and attach the tender PDF (e.g.
`backend/data/sample_tender.pdf`). The analysis runs through the engine and the
requirements, deadlines and forms appear when it finishes; progress is shown
under **Unterlagen**. Parsing/OCR and Groq rate limits can affect run time;
LLM results are cached, so re-analysing the same PDF is fast.

Set `VITE_API_URL` if the workspace API is not on `http://localhost:8000/api`.

## Tests

```bash
cd tender-workspace && pytest               # workspace API
cd backend && .venv/Scripts/python -m pytest # analysis engine (no LLM needed)
cd frontend && npm run build                 # type check + production build
```

The live LLM scripts in `backend/tests` run with `python -m tests.product.test_deadlines`
etc. Some explicitly use local Ollama. To check Groq with a synthetic prompt,
run `python -m tests.llm.test_api_provider` from `backend/` using its virtual
environment.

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

Groq HTTP 429 means analysis is waiting on the provider's quota. The UI shows
its retry countdown. `EXTERNAL_RATE_LIMIT_WAIT_SECONDS` in `backend/.env`
(default 300) caps automatic rate-limit sleeps across a structured request,
including output repairs and model fallback. If the provider asks for a longer
wait, the job fails visibly rather than repeatedly retrying. Wait for the quota
to recover, then choose **Documents ? Analyse again**; valid cached responses
are reused when caching is enabled. Restart both Python servers after updating
this code and refresh the browser to load the new status display.

Local consumption controls (configured in `backend/.env`):
- `EXTERNAL_TOKENS_PER_MINUTE=6000`: space requests using estimated input,
  JSON schema and the full output allowance. This is pacing, not an exact
  tokenizer or a guarantee against provider limits.
- `EXTERNAL_MIN_REQUEST_INTERVAL_SECONDS=15`: minimum request spacing.
- `EXTERNAL_RUN_TOKEN_BUDGET=150000`: stop before the next request would
  exceed this estimated allowance within one analysis job. Retries and model
  fallback count; cache hits do not. Set zero to disable a control.

These settings preserve model choices and review stages. The frontend shows
pacing waits. Large jobs may stop at the cap; retrying reuses successful cached
responses but starts a new per-run budget. This is not a daily account quota,
not shared across server processes, and it resets on restart. Other applications
using the same Groq organization can still exhaust its quota.

### Evidence-based accuracy review

Native PDF tables now retain rows and columns in a single source unit; the
parser cache version is incremented so older flattened parses are not reused.
Artifact review can select global source-unit indices separately for identity,
timing, signatures and alternatives. Code resolves them to original source text;
source references alone do not establish a claim, so relationship checks remain.
An unrelated optional parent link no longer overrides independently grounded
artifact timing. Unverified identity/signature claims do not erase other valid
fields. Template input labels must occur in the source before they are exported.

A separate batched review classifies deadline events without first-pass labels;
it cannot alter dates, offsets or citations. This adds API requests, subject to
existing pacing/cache controls. Explicit CET/MEZ and CEST/MESZ labels use their
standard UTC offsets; ambiguous timezone labels are not guessed. Results need
comparison with source documents before relying on readiness scores. No live
model quality improvement is implied by the offline regression tests.

Local token budgeting and pacing are currently disabled in `backend/.env`
(all three controls are zero); Groq still enforces its own quotas. The output
completion allowance remains set to keep structured responses bounded.
Connection establishment failures are retried independently of output repair,
with `EXTERNAL_CONNECT_RETRIES=3` additional attempts and exponential delays
starting at `EXTERNAL_CONNECT_RETRY_DELAY_SECONDS=1`. Exhaustion reports a
connection error rather than a schema error. TLS verification stays enabled.
