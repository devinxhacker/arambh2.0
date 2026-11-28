"""Arambh AI Services — RAG + LangGraph Agents with 7-Stage Research Framework"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging, os

from app.rag.vector_store import init_vector_store
from app.embeddings.embedding_service import init_embeddings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🤖 Initializing AI Services (Enhanced 7-Stage Pipeline)...")
    await init_embeddings()
    await init_vector_store()
    logger.info("✅ AI Services ready — Temporal+Conflict-Aware Evidence Verification enabled")
    yield

app = FastAPI(
    title="Arambh AI Services",
    version="2.0.0",
    description="Enhanced RAG with Temporal and Conflict-Aware Evidence Verification",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

from app.api import chat_router, ingest_router, eval_router
app.include_router(chat_router, prefix="/ai")
app.include_router(ingest_router, prefix="/ai")
app.include_router(eval_router, prefix="/ai")

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "ai-services",
        "pipeline": "7-stage-enhanced",
        "features": {
            "temporal_retrieval": True,
            "conflict_detection": True,
            "evidence_verification": True,
            "citation_validation": True,
            "abstention": True,
        }
    }
