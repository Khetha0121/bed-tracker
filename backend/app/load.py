"""Rebuild the tables from data/. Run: python -m app.load"""
import csv, io, os, pathlib, re
import pandas as pd
from app.db import connect

HERE = pathlib.Path(__file__).parent
DATA = pathlib.Path(os.getenv("DATA_DIR", HERE.parents[1] / "data"))
POSTCODE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}\b")
COUNCIL = "https://www.southampton.gov.uk/planning-building-control/planning-building-control-online-documents/student-accommodation-position-statement-as-of-1-april-2026/"
PDF_URLS = {"Planning_Application.pdf": "https://www.southampton.gov.uk/moderngov/(S(14eft3rrwgn1aemi53ngn0ur))/documents/s84130/2%20Northam%20Rd%20Car%20Park%20PBSA%2025.00127.FUL%20PANEL%20REPORT.%20Final.pdf"}

def parse_saved_page(path):
    """Pull site rows (table rows with a postcode) from the saved council page."""
    rows = []
    for table in pd.read_html(io.StringIO(pathlib.Path(path).read_text(errors="ignore"))):
        for raw in table.astype(str).values.tolist():
            postcode = next((c for c in raw if POSTCODE.fullmatch(c.strip())), None)
            if not postcode:
                continue
            beds = [c for c in raw[raw.index(postcode) + 1:] if re.fullmatch(r"[\d,]+(\.0)?", c)]
            text = " ".join(raw).lower()
            status = ("under_construction" if "under construction" in text
                      else "proposed" if re.search("pending|proposed|determin", text)
                      else "approved" if re.search("permi|approved|not started", text)
                      else "unknown")
            rows.append({"name": raw[0], "status": status, "source_url": COUNCIL,
                         "beds": int(float(beds[-1].replace(",", ""))) if beds else None})
    return rows

def read_csv(name):
    with open(DATA / name, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def load():
    schemes = read_csv("schemes.csv")
    for path in sorted((DATA / "raw").glob("*.htm*")):
        schemes += parse_saved_page(path)
    if (DATA / "extracted.csv").exists():  # only rows a person approved
        schemes += [{"name": r["name"], "beds": r["beds"], "status": r["status"],
                     "source_url": f"{PDF_URLS[r['file']]}#page={r['page']}"}
                    for r in read_csv("extracted.csv") if r["approved"].strip().lower() == "yes"]
    with connect() as con:  # one transaction: all or nothing
        con.execute((HERE / "schema.sql").read_text())
        for r in read_csv("claims.csv"):
            con.execute("insert into claims (source, as_of, metric, value, url, verified) values (%s,%s,%s,%s,%s,%s)",
                        (r["source"], r["as_of"] or None, r["metric"], r["value"], r["url"], r["verified_by_me"] == "yes"))
        for r in schemes:
            con.execute("insert into scheme_rows (key, name, beds, status, source_url) values (%s,%s,%s,%s,%s)",
                        (re.sub(r"[^a-z0-9]", "", r["name"].lower()), r["name"], r["beds"] or None,
                         r["status"], r["source_url"]))
    print(f"loaded {len(schemes)} site rows")

if __name__ == "__main__":
    load()
