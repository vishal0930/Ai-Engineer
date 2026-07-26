# Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        AI Engineer Assessment                        │
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                   Q2 — Knowledge Base                        │  │
│   │                                                              │  │
│   │  raw_sources/ ──► scrape_web.py ──┐                          │  │
│   │  raw_sources/ ──► parse_pdf.py  ──┤                          │  │
│   │  raw_sources/ ──► parse_docs.py ──┤──► raw_records.jsonl     │  │
│   │                                   │         │                │  │
│   │                            clean_dedupe.py  │                │  │
│   │                                   │         ▼                │  │
│   │                            pii_redact.py ──► clean.jsonl     │  │
│   │                                             │                │  │
│   │                              chunk_and_embed.py              │  │
│   │                                             │                │  │
│   │                                    ChromaDB (local)          │  │
│   │                                             │                │  │
│   │                              retrieval_api/main.py           │  │
│   │                              POST /retrieve  GET /health     │  │
│   └──────────────────────────────────┬───────────────────────────┘  │
│                                      │ HTTP                         │
│              ┌───────────────────────┼───────────────────────┐      │
│              │                       │                       │      │
│   ┌──────────▼────────┐   ┌──────────▼────────┐   ┌─────────▼──┐   │
│   │  Q1 — Voice Agent  │   │  Q3 — Multi-Lang  │   │ Q4 — Nudge │   │
│   │                    │   │       Bots        │   │   Engine   │   │
│   │  LiveKit + OpenAI  │   │  ph bot / id bot  │   │            │   │
│   │  STT/TTS/LLM       │   │  LiveKit + OpenAI │   │ WS /audio  │   │
│   │                    │   │  Whisper + TTS    │   │ ──► ASR    │   │
│   │  Qualification     │   │  Market YAML cfg  │   │ ──► Diariz │   │
│   │  flow logic        │   │  KB-grounded      │   │ ──► Signal │   │
│   │  Escalation hook   │   │  Taglish/Bahasa   │   │ ──► Nudge  │   │
│   │  Mock CRM lead     │   │  Escalation       │   │ WS /nudges │   │
│   └────────────────────┘   └───────────────────┘   └────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Q2 — Knowledge Base

### Data Flow
```
Web / PDF / DOCX
      │
      ▼
[Parsers] → raw_records.jsonl
      │
      ▼
[DocumentCleaner] — SHA-256 dedup, min-length validation
      │
      ▼
[PIIRedactor] — regex mask: EMAIL, PHONE, NID
      │
      ▼
[Chunker] — 512-token sliding window, 64-token overlap
      │
      ▼
[OpenAI Embeddings] — text-embedding-ada-002
      │
      ▼
[ChromaDB] — cosine similarity HNSW index
      │
      ▼
[FastAPI /retrieve] — dense + optional BM25 hybrid re-rank
```

### Key Design Decisions
- **ChromaDB** chosen for zero-infra local persistence; swap to Qdrant/Pinecone for multi-node.
- **Hybrid retrieval**: cosine score (α=0.6) + BM25 (1-α=0.4). BM25 captures exact finance terms (e.g. "DP", "cicilan") that semantic search may miss.
- **Idempotent upserts**: chunk IDs are deterministic UUIDs (`uuid5(NAMESPACE_DNS, record_id::idx)`) so re-runs never create duplicates.
- **PII masking before indexing**: ensures the vector store never contains personal data.

---

## Q1 — Voice Agent

### Conversation State Machine
```
GREETING
    │
    ▼
NEEDS_DISCOVERY ──► ELIGIBILITY_CHECK
    │                     │
    │              ┌──────┴───────┐
    │              │              │
    ▼              ▼              ▼
OBJECTION    QUALIFIED    NOT_QUALIFIED
HANDLING         │              │
    │        DISPOSITION    DISPOSITION
    │            │              │
    └────────────┴──────────────┘
                 │
         ESCALATE (if triggered)
```

### KB Grounding
Every factual reply follows:
1. Caller utterance → `POST /retrieve` with caller text as query
2. Top chunk score checked against `VOICE_AGENT_SCORE_THRESHOLD` (0.40)
3. If score ≥ threshold: inject citation context into LLM system prompt
4. If score < threshold: trigger "I don't have that information" fallback
5. Log `call_id`, `query`, `chunk_id`, `score`, `latency_ms`

### Escalation
- Detected via keyword match against `eligibility_rules.json.escalation_triggers`
- Fires within 2 conversational turns
- Emits structured JSON event to `ESCALATION_WEBHOOK_URL`

---

## Q3 — Multilingual Bots

### Shared Runtime
```
bot.py
  │
  ├── load_market_config(market) ──► config/{market}.yaml
  │        │
  │        ├── ASR: language codes, provider, code-switching flag
  │        ├── TTS: voice_id
  │        ├── KB filters: {market: "ph"|"id"}
  │        └── Fallback/escalation messages (localized)
  │
  ├── SYSTEM_PROMPTS[market] ──► LLM persona + language rules
  │
  └── VoiceAssistant(stt, llm, tts, vad)
```

### Language Detection Strategy
- No explicit language detection module needed: Whisper-1 returns the detected language per segment.
- LLM persona rules instruct the model to mirror the caller's register (formal/colloquial/code-switched).
- Register matching is enforced by the system prompt, not hard-coded logic.

---

## Q4 — Real-Time Nudge Engine

### Processing Pipeline (per audio chunk)
```
Audio WebSocket frame
        │
        ▼ t=0ms
[OpenAI Whisper-1 STT] ──────────────────── ~820ms (P50)
        │
        ▼
[Diarizer: agent / customer assignment]
        │
        ▼
[SignalExtractor]
  ├── Rule-based (~2ms): keywords, patterns
  └── LLM (GPT-4o-mini, ~680ms): nuanced signals
        │
        ▼
[Nudge Gating]
  ├── Confidence threshold (< 0.60 → suppress)
  └── Cooldown window (same type within 30s → suppress)
        │
        ▼
[Nudge object] → WebSocket push to dashboard
        │
        ▼ t~1,510ms (P50)
[Browser Dashboard / CLI output]
```

### Signal → Nudge Mapping
| Signal | Priority | Example Nudge |
|--------|----------|---------------|
| `compliance_gap` | high | "Required disclosure missing: free_look_period. Read it before closing." |
| `buying_signal` | high | "Strong buying signal: 'sign me up'. Confirm next steps now." |
| `sentiment_negative` | medium/high | "Customer frustration detected. Acknowledge before continuing." |
| `missed_opportunity` | low | "Customer mentioned second vehicle. Suggest multi-vehicle offer." |
| `intent_shift` | low | "Topic shift detected. Check for new concern." |

### False-Positive Controls
1. **Confidence threshold**: nudges below 0.60 discarded
2. **Cooldown**: same signal type suppressed for 30s after last emit
3. **Expiry**: nudges marked expired after 120s (excluded from active display)
4. **Minimum text gate**: segments under 5 tokens skipped before LLM
5. **Reviewer labels**: every nudge has `reviewer_label` field for post-call human annotation

---

## Technology Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| LLM | OpenAI GPT-4o-mini | Low latency, strong instruction following, cost-effective |
| Embeddings | OpenAI text-embedding-ada-002 | Best-in-class retrieval performance |
| ASR | OpenAI Whisper-1 | Multilingual, handles code-switching |
| TTS | OpenAI TTS (nova/shimmer/onyx) | Low latency, natural prosody |
| Voice platform | LiveKit Agents | Open-source, WebRTC, cloud-hosted |
| Vector DB | ChromaDB | Zero-infra, Python-native, HNSW cosine |
| API framework | FastAPI + uvicorn | Async, typed, auto-docs |
| Real-time comms | WebSockets (websockets lib) | Native async push delivery |
| Config | pydantic-settings + dotenv | Type-safe, `.env` driven |
