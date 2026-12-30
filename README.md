# Southampton bed tracker

A full-stack application for comparing published estimates of purpose-built
student accommodation in Southampton. It brings source-level figures and a
partial list of individual sites into one dashboard, preserves links to the
original evidence, and highlights records that still need human review.

This is **not** an authoritative city-wide bed count. Sources can use different
dates, definitions, and counting methods, and the site list is intentionally
partial.

## Features

- Compare published figures for existing beds, beds needed, shortfalls, and the
  permitted pipeline.
- Filter the partial site list by construction status.
- Follow source links for individual claims and sites.
- Review data-quality warnings, including missing beds, unknown statuses,
  conflicting rows, and unverified figures.
- Ask questions with Gemini; answers are intended to use only dashboard records
  and documents linked from those records.
- Optionally extract candidate sites from planning PDFs and keep every candidate
  pending until a person verifies it.
- Expose the database data through FastAPI and optional FastMCP tools.

## Architecture

```mermaid
flowchart LR
    subgraph Sources["Local source data"]
        Claims["claims.csv"]
        Schemes["schemes.csv"]
        HTML["Saved council pages"]
        PDFs["Planning PDFs"]
        Extracted["extracted.csv<br/>human-approved candidates"]
    end

    Loader["Python loader<br/>app.load"]
    DB[("PostgreSQL")]
    API["FastAPI"]
    UI["React + Vite"]
    Gemini["Gemini API"]
    MCP["Optional FastMCP server"]

    Claims --> Loader
    Schemes --> Loader
    HTML --> Loader
    Extracted --> Loader
    PDFs -. optional extraction .-> Gemini
    Gemini -. candidate records .-> Extracted
    Loader --> DB
    DB <--> API
    API <--> UI
    DB <--> MCP
```

### Components

- `frontend/` contains the React and TypeScript dashboard. Vite serves it during
  development and creates the production `dist/` bundle.
- `backend/app/main.py` defines FastAPI health, data, and AI question routes.
- `backend/app/db.py` contains PostgreSQL queries for claims, sites, and checks.
- `backend/app/load.py` rebuilds the database from local source files.
- `backend/app/agent.py` provides the Gemini dashboard assistant.
- `backend/app/schema.sql` defines the `claims` and `scheme_rows` tables.
- `backend/extract.py` proposes sites from planning PDFs.
- `backend/mcp_server.py` exposes database reads through FastMCP.
- `backend/evaluate.py` is a separate Anthropic model comparison experiment,
  not part of the normal application.

## Data flow

### Dashboard ingestion

The loader reads `data/claims.csv`, `data/schemes.csv`, optional saved council
HTML from `data/raw/`, and optional approved rows in `data/extracted.csv`.

`python -m app.load` runs the SQL in `backend/app/schema.sql`, which drops and
recreates the `claims` and `scheme_rows` tables before inserting the source
files. It is therefore a complete repeatable refresh, not an incremental
migration.

The API exposes the latest source row for each normalized site key. The
dashboard is still expected to show the site coverage as partial.

### AI dashboard assistant

When a user submits a question, FastAPI calls `backend/app/agent.py`. The Gemini
model receives the dashboard claims, sites, and quality checks through a
`get_dashboard` tool. To obtain supporting detail, it can call `read_source`
only for URLs already present in those dashboard records.

The assistant:

- downloads or reads cached linked PDFs/HTML,
- searches relevant passages,
- rejects URLs not allowed by the dashboard data,
- limits each IP/user process to 5 requests per minute and 100 per day,
- returns a source URL and exact quote when it can confirm one in the document.

The same dashboard can embed PDF and HTML source copies to reduce live network
dependencies. The currently defined saved sources are under
`backend/app/sources/`.

### PDF extraction and review

`backend/extract.py`:

1. Reads text-based PDFs from `data/pdfs/`.
2. Sends page-labelled text to Gemini.
3. Requests the Pydantic `Scheme` response shape: name, bed count, status, page,
   and supporting quote.
4. Writes candidates to `data/extracted.csv`.
5. Marks every candidate `approved=no`.
6. Records whether a quote and bed number are literally present on the cited
   page.

Extraction does not modify PostgreSQL. A reviewer must change `approved` to
`yes` only after checking the source. The local quote check proves text
presence, not semantic correctness or the whole truth of a claim.

The script refuses to overwrite an existing `data/extracted.csv`.

## Data model

```mermaid
erDiagram
    CLAIMS {
        int id PK
        text source
        date as_of
        text metric
        int value
        text url
        boolean verified
    }

    SCHEME_ROWS {
        int id PK
        text key
        text name
        int beds
        text status
        text source_url
    }
```

The tables have no foreign-key relationship. `scheme_rows` can contain multiple
observations for the same normalized site key; `/api/sites` returns the newest
row for each key.

## API

FastAPI runs on port `8000` by default. Interactive documentation is available
at `/docs`.

| Route | Method | Purpose |
| --- | --- | --- |
| `/health` | GET | Basic service health |
| `/api/claims` | GET | Source claims; optional `metric` filter |
| `/api/sites` | GET | Latest site rows; optional `status` filter |
| `/api/checks` | GET | Human-readable data-quality warnings |
| `/api/ask` | POST | Gemini question with up to 6 prior turns |

Example ask body:

```json
{
  "question": "Why do the shortfall figures differ?",
  "history": []
}
```

The ask endpoint requires `GEMINI_API_KEY`. It returns the answer, tool names
used, and an exact-source link/quote only when the source text could be
confirmed.

## Repository layout

```text
backend/
  app/
    main.py            FastAPI routes
    db.py              PostgreSQL reads
    load.py            Data ingestion
    agent.py           Grounded Gemini assistant
    schema.sql         Database tables
    sources/           Optional saved HTML/PDF source copies
  extract.py           PDF candidate extraction
  mcp_server.py        FastMCP integration
  evaluate.py          Anthropic comparison experiment
  tests/               API and parser tests
  requirements*.txt    Runtime, test, and extraction dependencies
data/
  claims.csv           Source-level figures
  schemes.csv          Seed site records
  extracted.csv        Human-reviewed PDF candidates
  raw/                 Optional saved council pages
  pdfs/                Planning PDFs
frontend/
  src/
    App.tsx            Dashboard
    Ask.tsx            AI question interface
    styles.css         Light/dark responsive styles
  .env.example         Local frontend API setting
docker-compose.yml     Local PostgreSQL and API
```

## Run locally

### Prerequisites

- Docker Desktop or Docker Engine with Compose
- Node.js and npm for the frontend
- Python 3.12 for standalone backend work

### Docker Compose

From the repository root:

```powershell
docker compose up --build
```

This starts PostgreSQL on Compose and the API on
<http://localhost:8000>, loads `data/`, and enables `/docs` and `/health`.

Start the dashboard in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL printed by npm, normally <http://localhost:5173>.

### Manual backend setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DATABASE_URL="postgresql://postgres:localonly@localhost:5432/beds"
python -m app.load
uvicorn app.main:app --reload --port 8000
```

### Environment variables

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | API, loader, MCP server | PostgreSQL connection string |
| `DATA_DIR` | Loader | Source directory; defaults to repository `data/` |
| `CORS_ORIGINS` | FastAPI | Comma-separated allowed origins |
| `VITE_API_URL` | Frontend | API origin; defaults to `http://localhost:8000` |
| `GEMINI_API_KEY` | Dashboard assistant and PDF extractor | Gemini credential |
| `GEMINI_MODEL` | Gemini integrations | Model override |

Create a repository-root `.env` for PDF extraction:

```dotenv
GEMINI_API_KEY=replace_me
GEMINI_MODEL=gemini-3.8-flash
```

The application defaults are `gemini-3.5-flash-lite` for dashboard questions and
`gemini-3.8-flash` for PDF extraction. Do not commit `.env`; it is ignored by
Git.

### Refresh the database

The Compose API container loads the data at startup. To refresh manually:

```powershell
docker compose run --rm api python -m app.load
```

This replaces all application tables, so do not run it against a database that
contains records you need to preserve.

## Extract PDF candidates

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-extract.txt
cd ..
# Put text-based PDFs in data/pdfs and add GEMINI_API_KEY to root .env
cd backend
python extract.py
```

Then review `data/extracted.csv` against the original PDFs and set verified
candidate rows to `approved=yes`. Reload them with `python -m app.load` or
`docker compose run --rm api python -m app.load`.

Scanned PDFs are not OCR'd.

## Tests

Backend tests require a throwaway PostgreSQL database because the loader drops
and recreates tables:

```powershell
docker compose run --rm -v .\backend:/srv api sh -c "pip install --user -r requirements-dev.txt && python -m pytest"
```

The tests cover API filters, council claim arithmetic, parameter safety, and
saved-page parsing with a synthetic fixture.

Build the frontend with:

```powershell
cd frontend
npm run build
```

## Optional MCP server

With `DATABASE_URL` configured:

```powershell
cd backend
python mcp_server.py
```

It provides:

- `find_sites(status)` - read partial site records
- `compare_claims(metric)` - compare source-level claims

## Deployment

The existing deployment shape is a PostgreSQL database, a Docker API service,
and a Netlify frontend:

1. Create and configure a PostgreSQL database.
2. Set `DATABASE_URL` in the backend environment.
3. Build/deploy `backend/` as a Docker Web Service.
4. Set `CORS_ORIGINS` to the deployed frontend origin.
5. Set `VITE_API_URL` to the deployed backend origin.
6. Build/deploy `frontend/` to Netlify with `npm run build` and `dist/`.

`VITE_API_URL` is compiled into the frontend bundle, so rebuild after changing
it.

## Known limitations

- Source claims may describe different populations or planning stages.
- The site inventory is partial and is not a city total.
- The council HTML parser depends on table layout and postcode detection.
- Gemini may misread or misclassify a source, so all candidates and answers
  need source verification.
- PDF-to-source URL mapping in `app.load.py` only covers
  `Planning_Application.pdf`.
- The database loader is destructive and is not a production migration system.
