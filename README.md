# Southampton bed tracker

Southampton bed tracker brings together published figures about purpose-built
student accommodation and a partial list of individual sites. It is designed
to make differences between sources visible, preserve links back to evidence,
and highlight work that still needs a person to check it. It is not an
authoritative city-wide bed count.

The project has two related data paths:

1. **Source claims and known sites** are loaded from CSV files and saved council
   web pages into PostgreSQL, then served by a small HTTP API to a React
   dashboard.
2. **Planning PDFs** can optionally be processed by Gemini to propose site
   records. Extracted rows include page and quote evidence, are checked against
   locally extracted PDF text, and require explicit human approval before the
   database loader will include them.

## Contents

- [How it works](#how-it-works)
- [Architecture](#architecture)
- [Technical decisions](#technical-decisions)
- [Data model](#data-model)
- [API](#api)
- [Run locally](#run-locally)
- [Extract candidate sites from PDFs](#extract-candidate-sites-from-pdfs)
- [Tests and supporting tools](#tests-and-supporting-tools)
- [Deployment](#deployment)
- [Known limitations](#known-limitations)
- [Repository map](#repository-map)

## How it works

### Dashboard data

The loader reads:

- `data/claims.csv`: source-level figures such as existing beds, need, shortfall,
  and permitted pipeline. `verified_by_me` is converted to the database's
  `verified` flag.
- `data/schemes.csv`: the initial list of individual accommodation sites.
- `data/raw/*.htm*`: optional saved council pages. The loader extracts table
  rows with postcodes and heuristically derives bed counts and planning status.
- `data/extracted.csv`: optional Gemini extraction results. Only rows whose
  `approved` field is `yes` are included.

The loader rebuilds the `claims` and `scheme_rows` tables, then inserts the
current inputs in a database transaction. The API reads these tables. The
dashboard fetches claims, sites, and quality checks, then renders source
comparisons, a filterable site list, and outstanding checks.

### PDF extraction and review

`backend/extract.py` is an optional, separate step; the dashboard does not call
Gemini. It reads every PDF in `data/pdfs/`, sends extracted page text and a
constrained prompt to the configured Gemini model, and asks for structured
scheme records. Each proposed record includes its name, bed count (or null),
status, page number, and supporting quote.

Before writing the CSV, the script checks whether each quote appears on the
reported page and, when a bed count is present, whether that number occurs in
the quote. It sets every new row's `approved` value to `no`. A person must
review the source PDF and change that value to `yes` before the loader imports
the row. A passing quote check is a text-match check, not proof that the quote
supports the interpretation.

The script deliberately exits rather than overwrite an existing
`data/extracted.csv`; rename or move the prior output before generating a new
one, taking care to preserve any approval decisions.

## Architecture

### Component diagram

This diagram shows the runtime services and the separate, optional extraction
workflow. The PDF extraction path writes a reviewable file; it does not write
to PostgreSQL directly.

```mermaid
flowchart LR
    subgraph Inputs["Curated and source data"]
        ClaimsCSV["claims.csv"]
        SchemesCSV["schemes.csv"]
        SavedPages["Saved council HTML"]
        PDFs["Planning PDFs"]
    end

    subgraph Review["Optional extraction and review"]
        Extractor["backend/extract.py"]
        Gemini["Gemini API"]
        ReviewCSV["extracted.csv<br/>human approval"]
        PDFs --> Extractor
        Extractor --> Gemini
        Gemini --> Extractor
        Extractor --> ReviewCSV
    end

    subgraph App["Dashboard application"]
        Loader["app.load"]
        DB[("PostgreSQL<br/>claims, scheme_rows")]
        API["FastAPI<br/>app.main + app.db"]
        UI["React dashboard<br/>Vite"]
        ClaimsCSV --> Loader
        SchemesCSV --> Loader
        SavedPages --> Loader
        ReviewCSV -. approved rows only .-> Loader
        Loader --> DB
        DB <--> API
        UI -->|"HTTP GET /api/*"| API
    end
```

### PDF extraction sequence

```mermaid
sequenceDiagram
    actor Reviewer
    participant Script as extract.py
    participant PDF as PDF files
    participant Gemini as Gemini API
    participant CSV as extracted.csv

    Reviewer->>Script: Run extraction
    Script->>Script: Load root .env and validate GEMINI_API_KEY
    Script->>Script: Refuse to overwrite existing output
    loop Each PDF in data/pdfs
        Script->>PDF: Extract text, page by page
        Script->>Gemini: Prompt plus numbered page text
        Gemini-->>Script: Structured Scheme records
        Script->>Script: Validate quote page and bed number
        Script->>Script: Set approved = no
    end
    Script->>CSV: Write candidates and evidence
    Reviewer->>PDF: Verify each candidate against its source
    Reviewer->>CSV: Mark reviewed rows approved = yes
```

### Dashboard request sequence

```mermaid
sequenceDiagram
    participant Browser as React dashboard
    participant API as FastAPI
    participant DB as PostgreSQL

    Browser->>API: GET /api/claims
    Browser->>API: GET /api/sites
    Browser->>API: GET /api/checks
    API->>DB: Query claims and latest site rows
    DB-->>API: Rows
    API-->>Browser: JSON responses
    Browser->>Browser: Render figures, site list, and checks
```

### Extraction/review workflow

```mermaid
stateDiagram-v2
    [*] --> PDFReady: PDF placed in data/pdfs
    PDFReady --> Extracted: Gemini returns parseable records
    PDFReady --> Skipped: No extractable text or unusable response
    Extracted --> QuoteChecked: Local page/number checks run
    QuoteChecked --> NeedsReview: approved = no
    NeedsReview --> Rejected: Reviewer leaves row unapproved
    NeedsReview --> Approved: Reviewer verifies evidence and sets yes
    Approved --> Loaded: Loader imports approved row
    Rejected --> [*]
    Loaded --> [*]
    Skipped --> [*]
```

## Technical decisions

- **Keep source claims separate from site records.** A claim is a number
  attributed to a document, date, and URL. A site is an individual scheme.
  Treating them separately avoids implying that a list of sites is a complete
  inventory or directly comparable to every source's aggregate figure.
- **Keep provenance with the data.** Claims carry their source URL and
  verification flag; sites carry a source URL; PDF candidates carry a filename,
  page, quote, model, and approval state. Dashboard links take users back to
  the supporting material.
- **Use AI for suggestions, not final facts.** Gemini returns records matching
  a Pydantic schema and a local check verifies quote placement and number
  presence. Neither step establishes semantic correctness, so human approval
  is required before loading.
- **Make ingestion repeatable from source files.** `app.load` rebuilds the two
  tables from the checked-in/current inputs in one transaction. This avoids
  stale rows accumulating across imports, but also means it is a destructive
  refresh rather than a safe incremental migration.
- **Keep the API read-only and small.** The FastAPI application exposes GET
  routes only; edits and approvals happen in CSV files, not through the
  dashboard API.
- **Use parameterized SQL.** Optional filters are passed as query parameters
  through psycopg rather than interpolated into SQL.
- **Keep the UI lightweight.** React fetches the three API resources and
  performs metric and status filtering in the browser. Vite builds and serves
  the frontend independently from the API.
- **Use environment configuration for deployment.** Database connection,
  CORS origins, frontend API URL, and Gemini credentials are provided through
  environment variables rather than committed secrets.

## Data model

The class diagram combines the actual persisted entities and the schema/model
boundaries used by the Python and TypeScript code. `Claim`, `Site`, and
`Scheme` are data shapes; the surrounding modules are responsibilities, not
Python classes.

```mermaid
classDiagram
    class Scheme {
        <<Pydantic model>>
        +str name
        +int beds nullable
        +Literal status
        +int page
        +str quote
    }

    class Claim {
        <<PostgreSQL row / UI type>>
        +int id
        +str source
        +date as_of nullable
        +str metric
        +int value
        +str url
        +bool verified
    }

    class Site {
        <<PostgreSQL row / UI type>>
        +int id
        +str key
        +str name
        +int beds nullable
        +str status
        +str source_url
    }

    class Extractor {
        <<module backend/extract.py>>
        +main()
        +quote_found(pages, page, quote, beds)
    }

    class Loader {
        <<module backend/app/load.py>>
        +load()
        +parse_saved_page(path)
    }

    class DatabaseQueries {
        <<module backend/app/db.py>>
        +claims(metric)
        +sites(status)
        +checks()
    }

    class Dashboard {
        <<React component>>
        +fetchClaims()
        +fetchSites()
        +fetchChecks()
    }

    Extractor ..> Scheme : validates Gemini response
    Loader ..> Scheme : reads approved CSV fields
    Scheme ..> Site : maps to site row after human approval
    Loader ..> Claim : inserts source figures
    Loader ..> Site : inserts seed, parsed, approved rows
    DatabaseQueries ..> Claim : reads
    DatabaseQueries ..> Site : reads and checks
    Dashboard ..> Claim : displays source comparisons
    Dashboard ..> Site : displays site list
```

### Entity relationship diagram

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
        int beds "nullable"
        text status
        text source_url
    }
```

The two tables intentionally have no foreign-key relationship. `scheme_rows`
can contain multiple source observations for a normalized name; the API
chooses the latest inserted row for each key when presenting the site list.
Claims remain independent source statements rather than being calculated from
those site rows.

## API

The API is served by FastAPI at the backend origin (port `8000` by default).
Interactive API documentation is available at `/docs`.

| Route | Query parameters | Response |
| --- | --- | --- |
| `GET /health` | None | `{"ok": true}` |
| `GET /api/claims` | Optional `metric` | Source claims ordered by metric and date |
| `GET /api/sites` | Optional `status` | Latest row per normalized site key |
| `GET /api/checks` | None | Human-readable data-quality warnings |

The checks report missing or non-positive bed counts, unknown statuses,
conflicting bed counts/statuses across source rows, and claims not yet marked
verified. They are review prompts, not automatic corrections.

## Run locally

### Run the API and database with Docker Compose

From the repository root:

```sh
docker compose up --build
```

Compose starts PostgreSQL, loads the files in `data/`, then starts the API.
Open:

- API: <http://localhost:8000>
- Interactive API docs: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>

The Compose setup does **not** start the React development server. To run the
dashboard, open a second terminal:

```sh
cd frontend
npm install
npm run dev
```

Then open the Vite URL printed in the terminal (typically
<http://localhost:5173>). The frontend defaults to `http://localhost:8000` for
its API. To use a different API origin, set `VITE_API_URL` in
`frontend/.env.local`; `frontend/.env.example` shows the local setting.

### Configuration

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | API, loader, MCP server | PostgreSQL connection string |
| `DATA_DIR` | Loader | Data directory; defaults to the repository's `data/` |
| `CORS_ORIGINS` | FastAPI | Comma-separated allowed browser origins; defaults to `http://localhost:5173` |
| `VITE_API_URL` | Frontend build/dev server | Backend base URL; defaults to `http://localhost:8000` |
| `GEMINI_API_KEY` | PDF extractor | Gemini credential; required to run extraction |
| `GEMINI_MODEL` | PDF extractor | Gemini model name; defaults to `gemini-3.8-flash` |

The extractor reads `.env` from the repository root. Create that file with:

```dotenv
GEMINI_API_KEY=your_key_here
# Optional:
# GEMINI_MODEL=gemini-3.8-flash
```

Do not commit API keys. The root `.gitignore` excludes `.env`.

### Refresh the database from local files

The Compose API container runs the loader on startup. To refresh manually, use
the configured Compose database:

```sh
docker compose run --rm api python -m app.load
```

**Warning:** the loader drops and recreates `claims` and `scheme_rows`. It
replaces those tables from the current files; do not point it at a database
whose contents must be preserved.

## Extract candidate sites from PDFs

1. Install the extraction dependencies in a Python environment:

   ```sh
   cd backend
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements-extract.txt
   ```

   On macOS/Linux, activate with `source .venv/bin/activate`.

2. Add `GEMINI_API_KEY` to the repository-root `.env` as shown above.
3. Place text-based PDF files in `data/pdfs/`. Scanned/image-only PDFs are not
   OCR'd by this workflow.
4. Run from `backend/`:

   ```sh
   python extract.py
   ```

5. Inspect `data/extracted.csv` against the original PDF. Confirm the site,
   bed count, status, page, and quote. Change `approved` from `no` to `yes`
   only for rows you have verified.
6. Refresh the database using the loader command above.

The script exits if `data/extracted.csv` already exists. Preserve any review
decisions before renaming or moving it.

## Tests and supporting tools

### Tests

The backend tests use PostgreSQL and the loader rebuilds its tables, so run
them only against the throwaway local Compose database:

```sh
docker compose run --rm -v ./backend:/srv api sh -c "pip install --user -r requirements-dev.txt && python -m pytest"
```

The tests cover API filtering, a claim arithmetic check, SQL-injection
resistance for a filter, and a synthetic fixture for the saved-page parser.
The parser test does not validate the parser against every live council page.

Build the frontend with:

```sh
cd frontend
npm run build
```

### Optional integrations

- `backend/mcp_server.py` exposes `find_sites` and `compare_claims` through a
  FastMCP server. It uses the same `DATABASE_URL` and database query module.
- `backend/evaluate.py` is a separate exploratory comparison script. It asks
  two Anthropic models questions without project data and writes
  `eval_answers.md`; it is not part of the dashboard or ingestion pipeline and
  requires `ANTHROPIC_API_KEY`.

## Deployment

The repository's existing deployment setup separates the API and frontend:

1. Create a PostgreSQL database (for example, on Neon) and keep its connection
   string private.
2. Load the source CSV data from a trusted machine or one-off deployment
   environment with `DATABASE_URL` set, using the loader. As noted above, this
   replaces the two application tables.
3. Deploy the backend as a Docker Web Service (the existing README setup uses
   Render with `backend` as the root directory). Configure `DATABASE_URL` and
   `CORS_ORIGINS` with the deployed frontend origin.
4. Deploy `frontend/` to Netlify. Set its build base directory to `frontend`,
   build command to `npm run build`, publish directory to `dist`, and
   `VITE_API_URL` to the deployed backend origin.

The frontend API URL is embedded at build time. Rebuild the frontend after
changing `VITE_API_URL`.

## Known limitations

- The checked-in site list is deliberately partial; it is not a city total.
- Source claims can use different dates, definitions, and counting methods.
  The dashboard presents them side by side but does not reconcile them.
- The current CSV flags show many claims as unverified. A source URL alone
  does not mean a figure has been checked.
- Saved-page parsing relies on HTML table layout, postcode detection, and
  keyword/number heuristics. It does not fetch or robustly interpret arbitrary
  council pages.
- Gemini output can omit, misclassify, or misinterpret a scheme. A successful
  quote and number check verifies only literal text presence; human review is
  required.
- The PDF-to-source URL mapping in `backend/app/load.py` currently covers only
  `Planning_Application.pdf`. Add a mapping before approving extracted rows
  from another filename.
- The loader is a full table rebuild, not a production migration system.

## Repository map

```text
backend/
  app/
    main.py            FastAPI routes and CORS
    db.py              PostgreSQL queries
    load.py            CSV/HTML/PDF-candidate ingestion
    schema.sql         Claims and scheme row tables
  extract.py           Optional Gemini-assisted PDF extraction
  mcp_server.py        Optional MCP tools for sites and claims
  evaluate.py          Separate model comparison experiment
  tests/               API and parser tests
  requirements*.txt    Runtime, development, and extraction dependencies
data/
  claims.csv           Source-level aggregate figures
  schemes.csv          Seed list of accommodation sites
  extracted.csv        Reviewed PDF-extraction candidates
  raw/                 Optional saved council pages
  pdfs/                PDF inputs for extraction
frontend/
  src/App.tsx          Dashboard data fetching and rendering
  src/styles.css       Dashboard styles
  package.json         Frontend scripts and dependencies
docker-compose.yml     Local PostgreSQL and API
```
