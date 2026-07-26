# Testing Plan

How to run, test, and verify all four components.

---

## Prerequisites

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
cp .env.example .env
# Fill in OPENAI_API_KEY, LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET
```

---

## Q2 — Knowledge Base

### How to run locally

```bash
cd knowledge-base

# Run the full pipeline (add source files to raw_sources/ first)
python scripts/scrape_web.py --input raw_sources/websites.txt
python scripts/parse_pdf.py  --input raw_sources/
python scripts/parse_docs.py --input raw_sources/
python scripts/clean_dedupe.py
python scripts/pii_redact.py
python scripts/chunk_and_embed.py

# Start the API
cd retrieval_api && python main.py
```

### Test scenarios

| Scenario | How to trigger | Acceptance criteria |
|----------|----------------|---------------------|
| **Health probe** | `GET /health` | Returns `{"status":"ok"}` with HTTP 200 |
| **Product query** | `POST /retrieve {"query":"health plan costs"}` | Top result from `product.health_insurance` category, score ≥ 0.70 |
| **Compliance query** | `POST /retrieve {"query":"pre-existing conditions eligibility"}` | Top result from `compliance.eligibility_rules`, score ≥ 0.75 |
| **Empty query** | `POST /retrieve {"query":""}` | Returns HTTP 422 with validation error |
| **Unavailable store** | Stop ChromaDB dir, call `/health` | Returns HTTP 503 `{"status":"unavailable"}` |
| **Hybrid retrieval** | Add `"hybrid":true` to request | Results re-ranked; BM25 boosts exact term matches |
| **PII not in results** | Query for a name/email that was in source | No PII appears in returned `content` fields |
| **Duplicate suppression** | Run pipeline twice on same input | Collection count unchanged on second run |

### 5 documented retrieval queries
See `knowledge-base/tests/retrieval_queries.md`.

---

## Q1 — Voice Agent

### How to run locally

```bash
cd voice-agent
python agent.py dev
# Opens a LiveKit session. Connect via the LiveKit developer sandbox
# at https://agents-playground.livekit.io or a SIP/PSTN number.
```

### Test scenarios

| Scenario | How to trigger | Acceptance criteria |
|----------|----------------|---------------------|
| **Cooperative caller** | Answer all questions naturally | Disposition = QUALIFIED, lead created in mock CRM |
| **Objection — "too expensive"** | Say "that's way too expensive" | Bot retrieves KB pricing FAQ and responds with cost justification |
| **Out-of-scope question** | Ask "what's the stock market doing?" | Bot says information is unavailable, offers human connection |
| **Human escalation** | Say "I want to speak to a supervisor" | Bot escalates within 2 turns, fires escalation webhook |
| **Conflicting details** | Give age 70 (out of range) | Disposition = NOT_QUALIFIED |
| **KB unavailable fallback** | Stop retrieval API, ask a product question | Bot apologises, escalates — does NOT fabricate an answer |
| **Required disclosure check** | Listen to wrap-up | Bot reads exclusions + free-look period disclosure verbatim |

### Transcripts
See `voice-agent/transcripts/`:
- `call_01_cooperative.md` — QUALIFIED
- `call_02_objection.md` — QUALIFIED after objection
- `call_03_escalation.md` — ESCALATED

---

## Q3 — Multilingual Bots

### How to run locally

```bash
cd multilingual-bots
python bot.py --market ph dev   # Philippines
python bot.py --market id dev   # Indonesia
```

### Philippines test scenarios

| Scenario | How to trigger | Acceptance criteria |
|----------|----------------|---------------------|
| **Cooperative (Taglish)** | Speak in Taglish (mixed English/Tagalog) | Bot responds in Taglish, uses "po/opo", finance terms natural |
| **Objection** | "Hindi ako interesado sa insurance" | Bot responds in Tagalog with objection handling |
| **Escalation in Tagalog** | "Gusto ko ng mas mataas na tao" | Escalation message delivered in Tagalog, no English switch |
| **Out-of-scope** | Ask about stock trading | Localised Tagalog fallback: "Hindi ko po agad masasagot…" |

### Indonesia test scenarios

| Scenario | How to trigger | Acceptance criteria |
|----------|----------------|---------------------|
| **Formal Bahasa** | Speak in standard Indonesian | Bot uses "Bapak/Ibu", formal register |
| **Colloquial Bahasa** | Use "lo/gue", informal speech | Bot switches to colloquial register ("gue", "lo", "nih") |
| **Finance loanwords** | Ask about "tenor dan cicilan" | Bot uses DP, cicilan, angsuran, denda naturally |
| **Javanese accent** | Simulate regional accent | ASR accuracy reported; bot still responds correctly |
| **Escalation colloquial** | "Minta orang lain dong" | Escalation in colloquial Bahasa, no formal switch |

### Transcripts
See `multilingual-bots/philippines/transcripts/` and `multilingual-bots/indonesia/transcripts/`.

---

## Q4 — Real-Time Nudge Engine

### How to run locally

```bash
# Terminal 1 — start the engine
cd realtime-nudges
python nudge_engine.py
# Dashboard: http://localhost:8080/dashboard

# Terminal 2 — run a simulation
python simulator.py \
  --text ../voice-agent/transcripts/call_02_objection.md \
  --call-id test-001

# Watch nudges appear in the browser dashboard in real time.
```

### Test scenarios

| Scenario | Input / Trigger | Expected nudge | Acceptance criteria |
|----------|----------------|----------------|---------------------|
| **Missed cross-sell** | Customer says "I have a second car" | `missed_opportunity` nudge | Emitted within 3s, priority=low, source_span contains "second car" |
| **Compliance gap** | Agent says "I'll have someone call you" without reading disclosure | `compliance_gap` nudge | Emitted with priority=high, disclosure_id in metadata |
| **Risky statement** | Agent says "you're definitely covered for everything" | `compliance_gap` (risky_statement) nudge | Confidence ≥ 0.85, message warns about absolute guarantees |
| **Rising frustration** | Customer says "This is ridiculous, I've been waiting two weeks" | `sentiment_negative` nudge | frustration_score ≥ 0.75, emitted within 3s |
| **Buying signal** | Customer says "Let's do it, sign me up" | `buying_signal` nudge | priority=high, buying_phrase in metadata |
| **Noisy/ambiguous call** | Short unintelligible audio chunk | No nudge | Suppressed (confidence below threshold OR blank transcript) |
| **Cooldown suppression** | Same signal type fired twice within 30s | Second nudge suppressed | `suppressed_count` increments, no duplicate in dashboard |
| **Expiry** | Wait 120s after a nudge is emitted | Nudge marked expired | `GET /nudges/{call_id}?active_only=true` returns empty |

### Latency verification

```bash
# After a simulation run:
curl http://localhost:8080/summary/test-001
# Expected: p50_latency_ms < 3000, p95_latency_ms < 6000
```

See `realtime-nudges/latency_report.md` for measured figures.

### False-positive analysis
See `realtime-nudges/latency_report.md` — False-Positive Analysis section.

---

## Acceptance Criteria Summary

| Requirement | Check |
|-------------|-------|
| KB: /health returns 200 when store reachable | ✅ `GET /health` |
| KB: /health returns 503 when store unreachable | ✅ Stop ChromaDB, check response |
| KB: /retrieve returns 422 on blank query | ✅ `POST /retrieve {"query":""}` |
| KB: Hybrid retrieval flag works | ✅ `"hybrid":true` in request |
| KB: ≥5 documented retrieval tests | ✅ `tests/retrieval_queries.md` |
| Voice: Disposition logic (qualified/not/escalate) | ✅ 3 transcripts |
| Voice: KB-grounded objection handling | ✅ call_02_objection.md |
| Voice: Safe fallback when KB unavailable | ✅ call_03_escalation.md |
| Voice: Escalation within 2 turns | ✅ call_03_escalation.md |
| Voice: Required disclosures read | ✅ call_01_cooperative.md |
| PH bot: Taglish code-switching | ✅ ph_call_01_cooperative.md |
| PH bot: Escalation in Tagalog | ✅ ph_call_02_objection.md |
| ID bot: Formal + colloquial register matching | ✅ id_call_01_formal.md + id_call_02_colloquial_javanese.md |
| ID bot: Regional accent observation | ✅ id_call_02_colloquial_javanese.md |
| Nudge: P50 ≤ 3s, P95 ≤ 6s | ✅ latency_report.md |
| Nudge: Compliance gap example | ✅ latency_report.md Worked Example 1 |
| Nudge: Missed opportunity example | ✅ latency_report.md Worked Example 2 |
| Nudge: Cooldown suppression | ✅ simulator + `/nudges/{id}` poll |
| Nudge: Dashboard delivery | ✅ WebSocket `/nudges` + browser UI |
