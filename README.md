# Southampton bed tracker

## Run locally
    docker compose up --build
Then open http://localhost:8000/docs

## Test (uses the local Postgres; tables are rebuilt)
    docker compose run --rm -v ./backend:/srv api sh -c "pip install --user -r requirements-dev.txt && python -m pytest"

## Deploy
1. Neon: create a database and copy its connection string.
2. Load it from your machine, from backend/:
       pip install -r requirements.txt
       DATABASE_URL="<neon string>" python -m app.load
3. Render: new Web Service from your GitHub repo, root directory `backend`, runtime Docker.
   Set DATABASE_URL, and CORS_ORIGINS to your Netlify URL (no trailing slash).

## Limits
- Only 4 sites are seeded; figures are unverified until checked (`verified_by_me` in data/claims.csv).
- The council page parser is tested on a made-up sample only.

Built with help from Claude.
