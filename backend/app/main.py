import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware
from app import agent, db

app = FastAPI(title="Southampton bed tracker")
app.add_middleware(CORSMiddleware, allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
                   allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","))

class Turn(BaseModel):
    role: str = Field(pattern="^(user|model)$")
    text: str = Field(max_length=2000)

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    history: list[Turn] = Field(default=[], max_length=6)

@app.post("/api/ask")
def ask(q: Question):
    if not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(503, "The assistant is not set up on this server.")
    if not agent.allow():
        raise HTTPException(429, "Question limit reached. Please try again later.")
    try:
        return agent.ask(q.question, [t.model_dump() for t in q.history])
    except Exception as e:
        print("ask failed:", type(e).__name__, e)
        raise HTTPException(502, "The model could not answer just now. Try again shortly.")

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
