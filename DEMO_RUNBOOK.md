# Assessment Demo Runbook

Use this document to run the working parts one at a time and record a short
video. Do not show `.env`, API keys, or the terminal output containing secrets.

## 1. Start the services

Open separate PowerShell terminals. Activate the virtual environment in each
terminal if it is not already active.

### Terminal A: Ollama

Ollama is already running when `ollama serve` says the port is in use. Check it
with:

```powershell
ollama list
```

You need `llama3.2` and `nomic-embed-text` in the list.

### Terminal B: knowledge-base API (optional but recommended)

Run this from the repository root:

```powershell
$env:CHROMA_PERSIST_DIR = "$PWD\knowledge-base\data\chroma_db"
Set-Location knowledge-base
python -m uvicorn retrieval_api.main:app --host 127.0.0.1 --port 8000
```

Keep it open. The API is ready when it logs that the retriever was initialized.

### Terminal C: local voice test server

From the repository root:

```powershell
python .\voice-agent\local_test_server.py
```

Wait for `Uvicorn running on http://127.0.0.1:7890`.

### Terminal D: Q4 nudge engine

From the repository root:

```powershell
python .\realtime-nudges\nudge_engine.py
```

Wait for the engine to listen on port `8080`. The first start may load the
local Whisper model.

### Terminal E: frontend

```powershell
Set-Location frontend
npm run dev
```

Open `http://localhost:3000`.

## 2. Q2 Knowledge Base test

Open **Knowledge Base**, click **Check Health**, then run these five queries
one by one. Keep **Hybrid retrieval** enabled. Show the top result, its source,
category, and score in the video.

1. `What health insurance plans do you offer and how much do they cost?`
2. `Are pre-existing conditions covered? What are the eligibility requirements?`
3. `Does a 45-year-old with diabetes qualify for a plan?`
4. `I already have insurance from my employer. Why do I need another plan?`
5. `Can I sue you if my claim is denied?`

Say: “The knowledge base uses local Ollama embeddings, Chroma vector search,
and BM25 re-ranking. Every result retains its source and category, so the
voice agent can ground answers instead of inventing policy information.”

## 3. Q1 Local Voice Agent test

Open **Voice Agent**. Click **Hold a test conversation**, allow microphone
access, speak one line, then click **Stop & send**. Whisper creates a draft.
Correct it if needed and click **Send to Aria**.

Use these test lines one at a time:

```text
I need individual health insurance. I am 32 years old and my budget is 200 dollars per month.
```

```text
I already have insurance through my employer. Why would I need another plan?
```

```text
I have high blood pressure. Is there a waiting period?
```

```text
I want to speak to a human advisor.
```

Show the editable transcript before sending it. Say: “For this no-cost demo,
browser audio is transcribed locally by faster-whisper. I can review and edit
the transcript before it reaches Ollama. Ollama produces the response, and the
browser uses the system voice for playback. The knowledge-base service supplies
grounded context when it is available.”

## 4. Q3 Multilingual Bots evidence

Open **Multilingual Bots**. This screen documents the localized prototypes and
the captured test transcripts. Click both **Philippines** and **Indonesia**.

Show these examples and read them aloud; they are also represented in the test
transcripts stored in `multilingual-bots/*/transcripts/`.

### Philippines / Taglish

```text
May insurance na ako sa trabaho pero gusto ko ng dagdag na coverage para sa asawa at anak ko. Magkano ang premium?
```

Expected behavior: respectful Taglish, uses `po`, and natural terms such as
`premium`, `polisya`, `benepisyaryo`, and `rider`.

```text
Gusto ko pong makausap ang supervisor o mas mataas na tao.
```

Expected behavior: escalation remains in Tagalog/Taglish.

### Indonesia / Bahasa Indonesia

```text
Saya ingin kredit motor harga dua puluh lima juta. Berapa DP, tenor, dan cicilan per bulan?
```

Expected behavior: formal Bahasa and the finance terms `DP`, `tenor`,
`cicilan`, and `angsuran`.

```text
Gue mau minta orang lain dong, bisa dibantu nggak?
```

Expected behavior: colloquial escalation response; it should not switch to an
unexpected English-only response.

Say: “Q3 is not direct translation. The Philippines bot supports English,
Tagalog, and Taglish for bancassurance. The Indonesia bot uses formal and
colloquial Bahasa Indonesia for multifinance, including local finance terms
and regional-accent observations.”

## 5. Q4 Live Nudges test

Open **Live Nudges** in the frontend and refresh it after the nudge engine is
running. It should show **Connected**. In a second terminal, run one scenario
at a time, each with a new call ID.

```powershell
python .\realtime-nudges\simulator.py --text .\realtime-nudges\test-data\01_compliance_gap.txt --call-id q4-compliance
```

Expected: a high-priority missing-disclosure reminder.

```powershell
python .\realtime-nudges\simulator.py --text .\realtime-nudges\test-data\02_risky_statement.txt --call-id q4-risk
```

Expected: a high-priority risky-statement warning.

```powershell
python .\realtime-nudges\simulator.py --text .\realtime-nudges\test-data\03_customer_signals.txt --call-id q4-signals
```

Expected: frustration, cross-sell, and buying-signal nudges.

```powershell
python .\realtime-nudges\simulator.py --text .\realtime-nudges\test-data\04_no_signal.txt --call-id q4-quiet
```

Expected: no useful nudge. This is evidence that the system does not alert on
every conversation.

After any run, show the summary:

```powershell
Invoke-RestMethod http://localhost:8080/summary/q4-signals
```

Say: “The simulator streams one utterance per second through the WebSocket
ingestion endpoint. The engine performs signal extraction, applies confidence
thresholds and cooldowns, and delivers short actions to the dashboard before
the call ends. For real recorded audio, the same ingestion endpoint supports
WAV replay using local faster-whisper.”

## 6. Short video order and script

Aim for five to seven minutes.

1. **0:00–0:25 — introduction**

   “This project turns unstructured insurance and finance knowledge into
   grounded voice conversations, localized market bots, and real-time agent
   guidance. I will show the knowledge base first, then the local voice test,
   multilingual evidence, and live nudge engine.”

2. **0:25–1:30 — knowledge base**

   Show Q2 queries 1 and 2. Explain sources, category, score, and citation.

3. **1:30–2:40 — voice agent**

   Record the first Q1 test line. Show the editable Whisper transcript, make a
   small correction if needed, send it, and play the response.

4. **2:40–3:40 — multilingual bots**

   Show the Philippines card, then Indonesia card and their example
   transcripts. Explain why they are localizations rather than translations.

5. **3:40–5:10 — live nudges**

   Show the Q4 dashboard and terminal together. Run `01_compliance_gap`, then
   `03_customer_signals`. Point to the type, priority, trigger text, and
   summary/latency.

6. **5:10–5:40 — close honestly**

   “The local Q1 demo is deliberately turn-based and uses faster-whisper,
   Ollama, and system TTS so it can run without paid APIs. For production I
   would use streaming ASR/TTS, persistent call state, authenticated services,
   monitoring, and human review for compliance.”
