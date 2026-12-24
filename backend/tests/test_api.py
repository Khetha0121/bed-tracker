"""Needs a throwaway Postgres: the loader drops and recreates the tables."""
from fastapi.testclient import TestClient
from app.load import load, parse_saved_page
from app.main import app

client = TestClient(app)

def setup_module():
    load()

def test_claims_filter():
    rows = client.get("/api/claims", params={"metric": "existing_beds"}).json()
    assert len(rows) >= 4 and {r["metric"] for r in rows} == {"existing_beds"}

def test_council_arithmetic():
    v = {r["metric"]: r["value"] for r in client.get("/api/claims").json() if r["source"] == "council_statement"}
    assert v["need_beds"] - v["existing_beds"] == v["shortfall_beds"]

def test_sites_filter():
    rows = client.get("/api/sites", params={"status": "under_construction"}).json()
    assert "Unilife Castle Way" in [r["name"] for r in rows]

def test_input_is_not_run_as_sql():
    assert client.get("/api/sites", params={"status": "' or 1=1 --"}).json() == []

def test_parser(tmp_path):
    page = tmp_path / "p.html"  # made-up fixture
    page.write_text("<table><tr><td>Test House</td><td>SO14 1AA</td><td>1,200</td><td>Under construction</td></tr></table>")
    assert parse_saved_page(page)[0]["beds"] == 1200
