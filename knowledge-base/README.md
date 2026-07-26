# Knowledge Base (Q2)

Production-ready RAG knowledge base that ingests mixed business content, cleans it, embeds it, and exposes a retrieval API with citations.

---

## Pipeline Stages

```
raw_sources/
  ├── websites.txt       → scrape_web.py
  ├── *.pdf              → parse_pdf.py
  └── *.docx             → parse_docs.py
          │
          ▼
  data/raw/raw_records.jsonl
          │
          ▼ clean_dedupe.py (SHA-256 dedup, min-length 50 chars)
          │
          ▼ pii_redact.py (mask EMAIL, PHONE, NID → typed placeholders)
          │
          ▼
  data/cleaned/pii_redacted_records.jsonl
          │
          ▼ chunk_and_embed.py (512-token sliding window, 64-token overlap)
          │       └─ OpenAI text-embedding-ada-002
          │
          ▼
  ChromaDB (data/chroma_db/)
          │
          ▼
  retrieval_api/main.py → POST /retrieve, GET /health
```

---

## Record Schema

Defined in `schema/record_schema.json`. Every record has:

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Stable unique ID (e.g. `web_abc123`) |
| `source` | enum | `web`, `pdf`, or `docx` |
| `domain` | string\|null | Hostname for web records |
| `url` | string\|null | Source URL (null for PDF/DOCX) |
| `title` | string | Document title |
| `content` | string (≥50 chars) | Cleaned plain-text body |
| `language` | string | BCP-47 code (e.g. `en`, `tl`, `id`) |
| `crawl_time` | ISO-8601 | Extraction timestamp |
| `metadata.pipeline_version` | semver | e.g. `"1.0.0"` |
| `metadata.category` | string | Taxonomy leaf node |
| `metadata.pii_redacted` | bool | True after redaction |
| `metadata.pii_masks` | int | Count of values masked |
| `metadata.content_hash` | string | SHA-256 of normalised content |

---

## Chunking Strategy

- **Algorithm**: sliding-window token chunking using `tiktoken` (cl100k_base)
- **Chunk size**: 512 tokens (configurable via `--chunk-size`)
- **Overlap**: 64 tokens (configurable via `--chunk-overlap`)
- **Why**: 512 tokens fits comfortably inside the embedding model's context window while keeping chunks semantically coherent. 64-token overlap preserves cross-boundary context.
- **Idempotency**: chunk IDs are `uuid5(NAMESPACE_DNS, record_id::chunk_index)` — re-running never creates duplicates.

---

## Category Taxonomy

Defined in `data/taxonomy.yaml`. Three top-level categories:

```
product/
  ├── health_insurance
  ├── business_loan
  ├── bancassurance
  ├── consumer_finance
  └── partnership_benefits

compliance/
  ├── eligibility_rules
  ├── required_disclosures
  ├── data_privacy
  └── kyc_aml

faq/
  ├── pricing_objections
  ├── coverage_questions
  ├── claims_process
  ├── payment_terms
  └── escalation
```

---

## Retrieval & Ranking

### Dense retrieval
- Cosine similarity search in ChromaDB using HNSW index
- Query embedded with same model as corpus (`text-embedding-ada-002`)

### Hybrid re-ranking (when `hybrid=true`)
- BM25 scores computed in-process using term frequency
- Combined score: `0.6 × cosine + 0.4 × BM25_normalised`
- Re-ranked descending, then trimmed to `top_k`
- BM25 improves recall for exact finance terms (e.g. "cicilan", "DP", "free-look") that semantic search may under-rank

### Citation
Every result includes a `Citation` object:
```json
{
  "record_id": "kb_faq_001",
  "title": "FAQ — Is Your Insurance Too Expensive?",
  "source": "web",
  "url": "https://example-insure.com/faq/pricing",
  "page": null,
  "category": "faq.pricing_objections",
  "retrieved_at": "2025-01-15T10:35:00Z"
}
```

---

## Retrieval Test Results

See `tests/retrieval_queries.md` for 5 documented queries.

**Summary**: 4/5 CORRECT, 1/5 PARTIALLY CORRECT (gap in KB content, not retrieval failure).

---

## PII Handling

- Email, phone numbers, and national ID numbers are detected with regex patterns
- Replaced with typed placeholders: `[EMAIL]`, `[PHONE]`, `[NID]`
- Mask count recorded in `metadata.pii_masks`
- PII masking runs **before** embedding — no personal data enters the vector store
- Source documents with PII are never stored; only masked versions are indexed

---

## Versioning

- Every record carries `metadata.pipeline_version` (semver string)
- Breaking schema changes increment the major version
- Current version: `1.0.0`

---

## Source Tracking

- `id` is derived from a SHA-256 hash of the URL (web) or filename + size (PDF/DOCX)
- Stable across re-runs for the same source
- `citation.source` and `citation.url` always traceable back to origin
