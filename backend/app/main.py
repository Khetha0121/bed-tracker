import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app import db

app = FastAPI(title="Southampton bed tracker")
app.add_middleware(CORSMiddleware, allow_methods=["GET"],
                   allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","))

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/api/claims")
def claims(metric: str | None = None):
    return db.claims(metric)

@app.get("/api/sites")
def sites(status: str | None = None):
    return db.sites(status)

@app.get("/api/checks")
def checks():
    return db.checks()
