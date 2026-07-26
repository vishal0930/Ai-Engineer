# AI Engineer Assessment

Four integrated AI solutions built on real production constraints.

| Component | Description |
|-----------|-------------|
| **Q1 — Voice Agent** | Health-insurance lead qualification over phone/web |
| **Q2 — Knowledge Base** | Production RAG pipeline: ingest → clean → embed → retrieve |
| **Q3 — Multilingual Bots** | Localized bots for Philippines (Taglish) and Indonesia (Bahasa) |
| **Q4 — Real-Time Nudges** | Streaming ASR + signal detection + live agent recommendations |

---

## Quick Start

### 1. Install Ollama (required — all LLM + embedding runs locally)

```bash
# Download from https://ollama.com and install, then:
ollama serve                        # keep this running in a terminal

ollama pull llama3.2                # LLM for reasoning (Q1, Q3, Q4)
ollama pull nomic-embed-text        # embedding model (Q2)
```

### 2. Clone and set up Python environment

```bash
git clone <your-repo-url>
cd ai-engineer-assessment

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
# Minimum required: LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET
# Everything else defaults to localhost Ollama — no cloud keys needed
```

**Required keys:**
| Variable | Used by | Where to get it |
|----------|---------|-----------------|
| `OLLAMA_HOST` | All components | Default `http://localhost:11434` |
| `OLLAMA_LLM_MODEL` | Q1, Q3, Q4 | Any model you pulled (`llama3.2`) |
| `OLLAMA_EMBED_MODEL` | Q2 KB pipeline | `nomic-embed-text` |
| `LIVEKIT_URL` | Q1, Q3 | cloud.livekit.io (free tier) |
| `LIVEKIT_API_KEY` | Q1, Q3 | cloud.livekit.io |
| `LIVEKIT_API_SECRET` | Q1, Q3 | cloud.livekit.io |
| `OPENAI_API_KEY` | *Optional* — LiveKit STT/TTS only | platform.openai.com |

---

## Component Setup and Run Instructions

### No-key local voice test (Q1)

For a free, turn-based browser demo, start Ollama and the retrieval API, then:

```bash
python voice-agent/local_test_server.py
cd frontend && npm run dev
```

Open the Voice Agent page and use **Local no-key test mode**. It records one
turn, transcribes it with local faster-whisper, sends the text to Ollama, and
uses the browser's installed system voice for the reply. The first request
downloads the selected public Whisper model once; no API key is required.

### Q2 — Knowledge Base Pipeline

```bash
cd knowledge-base

# Step 1: Scrape web sources
python scripts/scrape_web.py --input raw_sources/websites.txt

# Step 2: Parse PDFs (place .pdf files in raw_sources/)
python scripts/parse_pdf.py --input raw_sources/

# Step 3: Parse DOCX (place .docx files in raw_sources/)
python scripts/parse_docs.py --input raw_sources/

# Step 4: Clean and deduplicate
python scripts/clean_dedupe.py --input data/raw/raw_records.jsonl --output-dir data/cleaned/

# Step 5: Redact PII
python scripts/pii_redact.py --input data/cleaned/clean_records.jsonl --output-dir data/cleaned/

# Step 6: Chunk and embed into ChromaDB
python scripts/chunk_and_embed.py --input data/cleaned/pii_redacted_records.jsonl

# Start the Retrieval API
cd retrieval_api
python main.py
# → API live at http://localhost:8000
# → Health: GET http://localhost:8000/health
# → Query: POST http://localhost:8000/retrieve
```

**Sample retrieval request:**
```bash
curl -X POST http://localhost:8000/retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "What health plans do you offer?", "top_k": 3, "hybrid": true}'
```

---

### Q1 — Voice Agent

```bash
cd voice-agent
python agent.py dev
# → Agent ready. Connect via LiveKit dashboard or web call interface.
```

Test scenarios:
- Cooperative call → expect QUALIFIED disposition
- Say "too expensive" → KB pricing objection response
- Say "speak to a supervisor" → escalation within 2 turns
- Ask an out-of-scope question → polite fallback, no fabrication

---

### Q3 — Multilingual Bots

```bash
cd multilingual-bots

# Philippines bot
python bot.py --market ph dev

# Indonesia bot
python bot.py --market id dev
```

---

### Q4 — Real-Time Nudge Engine

```bash
cd realtime-nudges

# Start the nudge engine
python nudge_engine.py
# → WebSocket /audio/{call_id}  — audio input
# → WebSocket /nudges           — dashboard subscriber
# → GET /dashboard              — browser UI at http://localhost:8080/dashboard
# → GET /health                 — liveness probe

# Simulate a call (in a second terminal)
python simulator.py --text ../voice-agent/transcripts/call_02_objection.md --call-id test-001
# Watch nudges appear in the browser dashboard at http://localhost:8080/dashboard
```

---

## Environment Variables Reference

See `.env.example` for the full list with inline comments. Key variables:

### Ollama (all components)
| Variable | Default | Purpose |
|----------|---------|---------|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_LLM_MODEL` | `llama3.2` | LLM for reasoning (Q1, Q3, Q4) |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Embedding model for KB pipeline |

### Knowledge Base (Q2)
| Variable | Default | Purpose |
|----------|---------|---------|
| `CHROMA_PERSIST_DIR` | `./knowledge-base/data/chroma_db` | ChromaDB storage path |
| `CHROMA_COLLECTION` | `knowledge_base` | ChromaDB collection name |
| `RETRIEVAL_API_PORT` | `8000` | Retrieval API listen port |
| `RETRIEVAL_SCORE_THRESHOLD` | `0.35` | Minimum similarity to surface a result |
| `RETRIEVAL_TOP_K` | `5` | Default results per query |
| `HYBRID_RETRIEVAL` | `true` | Enable BM25 re-ranking |
| `PIPELINE_VERSION` | `1.0.0` | Semver stamped on every record |
| `CHUNK_SIZE` | `512` | Chunk size in tokens |
| `CHUNK_OVERLAP` | `64` | Overlap between chunks |

### Voice Agent (Q1)
| Variable | Default | Purpose |
|----------|---------|---------|
| `LIVEKIT_URL` | — | LiveKit cloud WebSocket URL |
| `LIVEKIT_API_KEY` | — | LiveKit API key |
| `LIVEKIT_API_SECRET` | — | LiveKit API secret |
| `OPENAI_API_KEY` | _(optional)_ | Only for LiveKit STT/TTS plugins |
| `VOICE_AGENT_TTS_VOICE` | `nova` | TTS voice (when OpenAI STT/TTS used) |
| `VOICE_AGENT_SCORE_THRESHOLD` | `0.40` | KB score below which fallback triggers |
| `ESCALATION_WEBHOOK_URL` | _(optional)_ | POST endpoint for escalation events |
| `CRM_MOCK_ENDPOINT` | _(optional)_ | POST endpoint for lead creation |
| `RETRIEVAL_API_URL` | `http://localhost:8000` | KB retrieval API |

### Multilingual Bots (Q3)
| Variable | Default | Purpose |
|----------|---------|---------|
| `PH_TTS_VOICE` | `shimmer` | TTS voice for Philippines bot |
| `ID_TTS_VOICE` | `onyx` | TTS voice for Indonesia bot |
| `PH_ESCALATION_WEBHOOK` | _(optional)_ | Escalation webhook for PH |
| `ID_ESCALATION_WEBHOOK` | _(optional)_ | Escalation webhook for ID |

### Real-Time Nudges (Q4)
| Variable | Default | Purpose |
|----------|---------|---------|
| `NUDGE_DASHBOARD_PORT` | `8080` | HTTP port (dashboard + API) |
| `NUDGE_LLM_MODEL` | `llama3.2` | Signal extraction LLM (Ollama) |
| `WHISPER_MODEL_SIZE` | `base` | faster-whisper model size |
| `NUDGE_CONFIDENCE_THRESHOLD` | `0.60` | Minimum confidence to emit nudge |
| `NUDGE_COOLDOWN_SECONDS` | `30` | Duplicate suppression window |
| `NUDGE_EXPIRY_SECONDS` | `120` | Nudge TTL in seconds |
| `COMPLIANCE_RULES_PATH` | `./realtime-nudges/config/compliance_rules.json` | Compliance rules |

---

## Architecture

See `ARCHITECTURE.md` for the full system diagram and design decisions.

## Testing Plan

See `TESTING_PLAN.md` for step-by-step test instructions and acceptance criteria.

## Known Limitations

- LiveKit `VoiceAssistant` API evolves rapidly; pin `livekit-agents==1.6.6`.
- `llama3.2` response latency on CPU is ~2–5s per turn; use a GPU or `llama3.2:1b` for faster responses.
- `nomic-embed-text` produces 768-dim vectors; if you switch models re-index the entire collection.
- ChromaDB is single-process; use Qdrant or Pinecone for multi-instance deployments.
- `faster-whisper base` WER ~8% on clean audio, ~18% on noisy mobile; use `small` or `medium` for better accuracy at the cost of speed.
- Simplified parity-based diarization in Q4; replace with Pyannote for production accuracy.
- TTS voices for Filipino/Indonesian are English models via LiveKit; native voices require Google/ElevenLabs.
- OllamaLLM stream wrapper uses a custom `llm.LLM` subclass; test against your exact `livekit-agents` version as the streaming API may differ.
