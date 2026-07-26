"""
Retriever — executes dense vector search (and optional BM25 re-ranking)
against ChromaDB using Ollama local embeddings for query vectorisation.
"""

import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
import ollama
from dotenv import load_dotenv

try:
    from citation import Citation          # direct run: python retriever.py
except ImportError:
    from .citation import Citation         # package run: python -m uvicorn retrieval_api.main:app

load_dotenv(override=True)

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
CHROMA_DIR = os.getenv(
    "CHROMA_PERSIST_DIR",
    str(BASE_DIR / "data" / "chroma_healthsecure")
)
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "knowledge_base")
DEFAULT_TOP_K = int(os.getenv("RETRIEVAL_TOP_K", 5))
SCORE_THRESHOLD = float(os.getenv("RETRIEVAL_SCORE_THRESHOLD", 0.35))

# ---------------------------------------------------------------------------
# BM25 helper (pure-Python, no extra deps)
# ---------------------------------------------------------------------------
def _bm25_score(
    query_tokens: List[str],
    doc_tokens: List[str],
    k1: float = 1.5,
    b: float = 0.75,
    avg_dl: float = 100.0,
) -> float:
    dl = len(doc_tokens)
    freq: Dict[str, int] = {}
    for t in doc_tokens:
        freq[t] = freq.get(t, 0) + 1
    score = 0.0
    for t in query_tokens:
        f = freq.get(t, 0)
        if f:
            score += (f * (k1 + 1)) / (f + k1 * (1 - b + b * dl / avg_dl))
    return score


def _hybrid_rerank(
    query: str,
    results: List[Dict[str, Any]],
    alpha: float = 0.6,
) -> List[Dict[str, Any]]:
    """Combine cosine similarity (alpha) + BM25 (1-alpha) and re-sort."""
    q_tokens = query.lower().split()
    for r in results:
        bm25 = _bm25_score(q_tokens, r["content"].lower().split())
        bm25_norm = min(bm25 / 10.0, 1.0)
        r["score"] = alpha * r["score"] + (1 - alpha) * bm25_norm
    return sorted(results, key=lambda x: x["score"], reverse=True)


# ---------------------------------------------------------------------------
class Retriever:
    """Wraps Ollama embeddings + ChromaDB + optional BM25 re-ranking."""

    def __init__(self) -> None:
        # Ollama client — no API key needed, fully local
        self._ollama = ollama.Client(host=OLLAMA_HOST)
        self._embedding_model = EMBEDDING_MODEL

        self.chroma = chromadb.PersistentClient(path=CHROMA_DIR)
        self.collection = self.chroma.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            f"Retriever ready. Ollama model: {EMBEDDING_MODEL}. "
            f"Collection '{COLLECTION_NAME}' has {self.collection.count()} chunks."
        )

    def _embed_query(self, query: str) -> List[float]:
        """Embed a single query string using Ollama."""
        response = self._ollama.embeddings(model=self._embedding_model, prompt=query)
        return response.embedding

    def _chroma_to_results(
        self,
        chroma_result: Dict[str, Any],
        score_threshold: float,
    ) -> List[Dict[str, Any]]:
        results = []
        ids = chroma_result.get("ids", [[]])[0]
        documents = chroma_result.get("documents", [[]])[0]
        metadatas = chroma_result.get("metadatas", [[]])[0]
        distances = chroma_result.get("distances", [[]])[0]

        for chunk_id, doc, meta, dist in zip(ids, documents, metadatas, distances):
            score = float(1.0 - dist)          # cosine distance → similarity
            if score < score_threshold:
                continue
            citation = Citation(
                record_id=meta.get("record_id", chunk_id),
                title=meta.get("title", ""),
                source=meta.get("source", "unknown"),
                url=meta.get("source_url") or None,
                page=meta.get("page_count") or None,
                category=meta.get("category") or None,
            )
            results.append({
                "chunk_id": chunk_id,
                "score": round(score, 4),
                "content": doc,
                "citation": citation,
            })
        return results

    def retrieve(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        filters: Optional[Dict[str, Any]] = None,
        hybrid: bool = False,
        score_threshold: Optional[float] = None,
    ) -> Dict[str, Any]:
        threshold = score_threshold if score_threshold is not None else SCORE_THRESHOLD
        t0 = time.perf_counter()

        query_vector = self._embed_query(query)

        where_clause: Optional[Dict] = None
        if filters:
            clauses = [{k: {"$eq": v}} for k, v in filters.items()]
            where_clause = {"$and": clauses} if len(clauses) > 1 else clauses[0]

        n = min(top_k * 3 if hybrid else top_k, self.collection.count() or 1)
        chroma_result = self.collection.query(
            query_embeddings=[query_vector],
            n_results=n,
            include=["documents", "metadatas", "distances"],
            where=where_clause,
        )

        results = self._chroma_to_results(chroma_result, threshold)
        if hybrid and results:
            results = _hybrid_rerank(query, results)
        results = results[:top_k]

        return {
            "results": results,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "query": query,
        }

    def health_check(self) -> bool:
        """Return True when both ChromaDB and Ollama are reachable."""
        try:
            _ = self.collection.count()
            # Quick ping to Ollama
            self._ollama.list()
            return True
        except Exception as exc:
            logger.error(f"Health check failed: {exc}")
            return False
