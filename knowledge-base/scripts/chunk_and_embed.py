#!/usr/bin/env python3
"""
Splits cleaned + PII-redacted records into overlapping token-based chunks,
generates vector embeddings via Ollama (local), and upserts into ChromaDB.

Usage:
    python chunk_and_embed.py [--input data/cleaned/pii_redacted_records.jsonl]
                              [--chunk-size 512] [--chunk-overlap 64]
                              [--collection knowledge_base]

Prerequisites:
    ollama serve              # Ollama must be running
    ollama pull nomic-embed-text   # default embedding model
"""

import argparse
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
import ollama
from dotenv import load_dotenv

load_dotenv(override=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Defaults (overridable via CLI or env vars)
# ---------------------------------------------------------------------------
DEFAULT_INPUT = "data/cleaned/pii_redacted_records.jsonl"
DEFAULT_CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 512))
DEFAULT_CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 64))
DEFAULT_EMBEDDING_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
DEFAULT_COLLECTION = os.getenv("CHROMA_COLLECTION", "knowledge_base")
# Keep the curated HealthSecure index separate from retired imported datasets.
DEFAULT_CHROMA_DIR = os.getenv("CHROMA_PERSIST_DIR", "./data/chroma_healthsecure")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
PIPELINE_VERSION = os.getenv("PIPELINE_VERSION", "1.0.0")


# ---------------------------------------------------------------------------
# Word-based chunker (no tiktoken dependency needed for local stack)
# ---------------------------------------------------------------------------
class Chunker:
    """
    Word-based sliding-window chunker.
    Uses word count as a proxy for token count (1 token ≈ 0.75 words).
    Accurate enough for local embedding models that don't have tiktoken mappings.
    """

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ):
        # Convert token counts to approximate word counts
        self.chunk_words = max(1, int(chunk_size * 0.75))
        self.overlap_words = max(0, int(chunk_overlap * 0.75))

    def chunk(self, text: str) -> List[str]:
        """Return overlapping word-window chunks of the input text."""
        words = text.split()
        if not words:
            return []
        step = max(1, self.chunk_words - self.overlap_words)
        chunks = []
        start = 0
        while start < len(words):
            end = min(start + self.chunk_words, len(words))
            chunks.append(" ".join(words[start:end]))
            if end == len(words):
                break
            start += step
        return chunks


# ---------------------------------------------------------------------------
# Ollama embedding helper
# ---------------------------------------------------------------------------
def _check_ollama_model(model: str) -> None:
    """Verify the embedding model is available in Ollama; log a helpful error if not."""
    try:
        client = ollama.Client(host=OLLAMA_HOST)
        models = [m.model for m in client.list().models]
        if not any(model in m for m in models):
            logger.warning(
                f"Model '{model}' not found in Ollama. "
                f"Run: ollama pull {model}"
            )
    except Exception as exc:
        logger.warning(f"Could not verify Ollama models: {exc}")


def embed_texts(texts: List[str], model: str = DEFAULT_EMBEDDING_MODEL) -> List[List[float]]:
    """
    Embed a list of texts using Ollama's local embedding endpoint.
    Returns a list of float vectors, one per input text.
    """
    client = ollama.Client(host=OLLAMA_HOST)
    embeddings = []
    for text in texts:
        response = client.embeddings(model=model, prompt=text)
        embeddings.append(response.embedding)
    return embeddings


# ---------------------------------------------------------------------------
class EmbedderUpserter:
    """Chunks records, generates local embeddings via Ollama, upserts to ChromaDB."""

    def __init__(
        self,
        collection_name: str = DEFAULT_COLLECTION,
        chroma_dir: str = DEFAULT_CHROMA_DIR,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ):
        _check_ollama_model(embedding_model)
        self.embedding_model = embedding_model
        self.chunker = Chunker(chunk_size, chunk_overlap)

        Path(chroma_dir).mkdir(parents=True, exist_ok=True)
        self.chroma = chromadb.PersistentClient(path=chroma_dir)
        self.collection = self.chroma.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            f"ChromaDB collection '{collection_name}' ready at {chroma_dir}. "
            f"Existing docs: {self.collection.count()}"
        )

    def _existing_chunk_ids(self) -> set:
        result = self.collection.get(include=[])
        return set(result["ids"]) if result["ids"] else set()

    def process_records(
        self, records: List[Dict[str, Any]], batch_size: int = 20
    ) -> int:
        """Chunk, embed, and upsert all records. Returns total chunks upserted."""
        existing = self._existing_chunk_ids()
        total_upserted = 0

        all_ids: List[str] = []
        all_documents: List[str] = []
        all_metadatas: List[Dict[str, Any]] = []

        for record in records:
            record_id = record.get("id", str(uuid.uuid4()))
            content = record.get("content", "")
            chunks = self.chunker.chunk(content)
            chunk_total = len(chunks)

            for idx, chunk_text in enumerate(chunks):
                chunk_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{record_id}::{idx}"))
                if chunk_id in existing:
                    logger.debug(f"Skipping existing chunk: {chunk_id}")
                    continue

                meta = record.get("metadata", {})
                all_ids.append(chunk_id)
                all_documents.append(chunk_text)
                all_metadatas.append({
                    "chunk_id": chunk_id,
                    "record_id": record_id,
                    "chunk_index": idx,
                    "chunk_total": chunk_total,
                    "category": meta.get("category", ""),
                    "pipeline_version": meta.get("pipeline_version", PIPELINE_VERSION),
                    "source_url": record.get("url") or "",
                    "title": record.get("title", ""),
                    "source": record.get("source", ""),
                    "language": record.get("language", "en"),
                    "page_count": meta.get("page_count", 0),
                })

        if not all_ids:
            logger.info("No new chunks to upsert (all records already indexed).")
            return 0

        # Embed and upsert in batches (Ollama is single-threaded per request)
        for start in range(0, len(all_ids), batch_size):
            batch_slice = slice(start, start + batch_size)
            batch_texts = all_documents[batch_slice]
            batch_ids = all_ids[batch_slice]
            batch_metas = all_metadatas[batch_slice]

            logger.info(
                f"Embedding batch {start // batch_size + 1} "
                f"({len(batch_texts)} chunks) with {self.embedding_model} …"
            )
            embeddings = embed_texts(batch_texts, self.embedding_model)

            self.collection.upsert(
                ids=batch_ids,
                embeddings=embeddings,
                documents=batch_texts,
                metadatas=batch_metas,
            )
            total_upserted += len(batch_texts)
            logger.info(f"Upserted {total_upserted} chunks so far …")

        logger.info(
            f"Done. Total new chunks upserted: {total_upserted}. "
            f"Collection total: {self.collection.count()}"
        )
        return total_upserted


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Chunk cleaned records and upsert embeddings into ChromaDB via Ollama."
    )
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    parser.add_argument("--chunk-overlap", type=int, default=DEFAULT_CHUNK_OVERLAP)
    parser.add_argument("--collection", default=DEFAULT_COLLECTION)
    parser.add_argument("--chroma-dir", default=DEFAULT_CHROMA_DIR)
    parser.add_argument("--embedding-model", default=DEFAULT_EMBEDDING_MODEL,
                        help="Ollama embedding model (default: nomic-embed-text)")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        return

    records: List[Dict[str, Any]] = []
    with open(input_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    logger.warning(f"Skipping invalid JSON line: {exc}")

    if not records:
        logger.warning("No valid records found in input file.")
        return

    logger.info(f"Loaded {len(records)} records from {input_path}")
    upserter = EmbedderUpserter(
        collection_name=args.collection,
        chroma_dir=args.chroma_dir,
        embedding_model=args.embedding_model,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )
    upserter.process_records(records)


if __name__ == "__main__":
    main()
