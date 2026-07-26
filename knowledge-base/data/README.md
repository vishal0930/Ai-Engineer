# HealthSecure demo knowledge base

`raw/raw_records.jsonl` is the approved source set for the assessment demo. It contains only HealthSecure business documents: product catalogues, pricing, eligibility and underwriting rules, FAQs, objections, claims guidance, privacy controls, and escalation policies.

Run the pipeline from `knowledge-base` after ensuring Ollama and `nomic-embed-text` are available:

```powershell
.\.venv\Scripts\python.exe .\scripts\clean_dedupe.py
.\.venv\Scripts\python.exe .\scripts\pii_redact.py
.\.venv\Scripts\python.exe .\scripts\chunk_and_embed.py
```

The active vector store is `data/chroma_healthsecure`. Restart the retrieval API after embedding so it opens this curated store. The retired `data/chroma_db` store is not used by the application and can be removed once its currently running process has stopped.
