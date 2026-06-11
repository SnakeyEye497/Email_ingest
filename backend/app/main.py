from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.config import get_settings
from app.websocket import router as ws_router
from app.routers import ingest, threads, analytics, rag, agent, contacts, drafts, intelligence

settings = get_settings()

app = FastAPI(
    title="SenAI Agentic CRM Intelligence Platform",
    version="1.0.0",
    description="AI-powered CRM for autonomous email triage, classification, and response",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router)
app.include_router(threads.router)
app.include_router(analytics.router)
app.include_router(rag.router)
app.include_router(agent.router)
app.include_router(contacts.router)
app.include_router(drafts.router)
app.include_router(intelligence.router)
app.include_router(ws_router)


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/health")
async def health():
    return {"status": "ok"}
