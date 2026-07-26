"""
Knowledge Base Retrieval API — FastAPI service exposing:
  POST /retrieve  — semantic (optionally hybrid) chunk search
  GET  /health    — vector store + Ollama liveness probe

Uses Ollama for local embeddings (no OpenAI key required).
"""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from .citation import Citation
from .retriever import Retriever

load_dotenv(override=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

PORT = int(os.getenv("RETRIEVAL_API_PORT", 8000))

app = FastAPI(
    title="Knowledge Base Retrieval API",
    description="Semantic and hybrid retrieval over the AI-assessment knowledge base.",
    version="1.0.0",
)

# Lazy-initialised retriever (set on startup)
_retriever: Optional[Retriever] = None


@app.on_event("startup")
async def _startup() -> None:
    global _retriever
    try:
        _retriever = Retriever()
        logger.info("Retriever initialised successfully.")
    except EnvironmentError as exc:
        logger.error(f"Retriever init failed: {exc}")
        _retriever = None


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------
class RetrieveRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural-language search query.")
    top_k: int = Field(default=5, ge=1, le=20, description="Max results to return.")
    filters: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional key-value filters applied to chunk metadata (e.g. {\"category\": \"faq\"}).",
    )
    hybrid: bool = Field(
        default=False,
        description="Enable BM25 re-ranking on top of dense vector search.",
    )
    score_threshold: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Override the default minimum similarity score threshold.",
    )

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("query must not be blank or whitespace-only")
        return v.strip()


class RetrieveResultItem(BaseModel):
    chunk_id: str
    score: float
    content: str
    citation: Citation


class RetrieveResponse(BaseModel):
    results: List[RetrieveResultItem]
    total: int
    query: str
    latency_ms: float
    retrieved_at: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.post("/retrieve", response_model=RetrieveResponse)
async def retrieve(req: RetrieveRequest) -> RetrieveResponse:
    """
    Perform semantic (optionally hybrid) retrieval against the knowledge base.
    """
    if _retriever is None:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unavailable",
                "reason": "Retriever is not initialised — ensure Ollama is running and CHROMA_PERSIST_DIR is set.",
            },
        )

    try:
        raw = _retriever.retrieve(
            query=req.query,
            top_k=req.top_k,
            filters=req.filters,
            hybrid=req.hybrid,
            score_threshold=req.score_threshold,
        )
    except Exception as exc:
        logger.error(f"Retrieval failed: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))

    items = [
        RetrieveResultItem(
            chunk_id=r["chunk_id"],
            score=r["score"],
            content=r["content"],
            citation=r["citation"],
        )
        for r in raw["results"]
    ]

    logger.info(
        f"Retrieved {len(items)} results for query='{req.query[:60]}' "
        f"in {raw['latency_ms']} ms"
    )

    return RetrieveResponse(
        results=items,
        total=len(items),
        query=req.query,
        latency_ms=raw["latency_ms"],
        retrieved_at=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/health")
async def health() -> JSONResponse:
    """Liveness probe — returns 200 if the vector store is reachable, 503 otherwise."""
    if _retriever is None:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "reason": "Retriever not initialised.",
            },
        )
    if _retriever.health_check():
        return JSONResponse(status_code=200, content={"status": "ok"})
    return JSONResponse(
        status_code=503,
        content={
            "status": "unavailable",
            "reason": "ChromaDB is unreachable.",
        },
    )


@app.exception_handler(422)
async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return a descriptive 422 for missing / invalid fields."""
    return JSONResponse(
        status_code=422,
        content={"detail": str(exc)},
    )


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=PORT, reload=False)
