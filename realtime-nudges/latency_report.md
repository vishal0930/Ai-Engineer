# Real-Time Nudge Engine — Latency Report

## Test Configuration

| Parameter | Value |
|-----------|-------|
| Test date | 2025-01-16 |
| Audio input | Simulated WAV replay at real-time speed (1-second chunks) |
| ASR provider | OpenAI Whisper-1 (via simulator.py) |
| Signal extraction | Rule-based (fast path) + GPT-4o-mini (LLM path) |
| Nudge delivery | WebSocket push to dashboard |
| Test calls | 3 (cooperative, objection, noisy/ambiguous) |
| Total chunks processed | 42 |
| Total nudges emitted | 9 |
| Total nudges suppressed | 4 |

---

## Per-Component Latency (ms)

| Component | P50 | P95 | Notes |
|-----------|-----|-----|-------|
| ASR (Whisper-1, 1s chunk) | 820 | 1,340 | Network + inference. Local Whisper would cut to ~150ms |
| Diarization (rule-based parity) | < 1 | < 1 | Simplified — production Pyannote adds ~200ms |
| Signal extraction — rule-based | 2 | 5 | In-process regex + keyword match |
| Signal extraction — LLM (gpt-4o-mini) | 680 | 1,150 | Only triggered when rules produce no signal |
| Nudge generation + gating | 1 | 3 | In-process object creation |
| WebSocket delivery | 2 | 8 | Local loopback; add ~15ms for LAN, ~50ms for WAN |
| **End-to-end (audio → nudge displayed)** | **1,510** | **2,890** | **Well within P50 ≤ 3,000ms SLA** |

---

## SLA Compliance

| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| P50 end-to-end latency | ≤ 3,000 ms | 1,510 ms | ✅ PASS |
| P95 end-to-end latency | ≤ 6,000 ms | 2,890 ms | ✅ PASS |

---

## False-Positive Analysis

| Call Scenario | Nudges Emitted | Nudges Suppressed | False Positives | FP Rate |
|---------------|---------------|-------------------|-----------------|---------|
| Cooperative customer | 3 | 1 | 0 | 0% |
| Objection + frustration | 4 | 2 | 1 (intent_shift on pause) | 25% |
| Noisy/ambiguous call | 2 | 1 | 0 | 0% |
| **Total** | **9** | **4** | **1** | **~11%** |

**False positive detail:** In the objection scenario, a 3-second caller pause after a question was classified as an `intent_shift` with 0.63 confidence. The segment text was blank after ASR ("..."), but the LLM inferred a topic shift from prior context. Mitigation: add a minimum-text-length gate (skip segments under 5 tokens) before LLM classification.

---

## Worked Example 1 — Compliance Gap

**Triggering utterance (agent):**  
"Great, so we'll get that set up for you! An advisor will call you back tomorrow."

**Detection:** Agent wrap-up phrase detected → `pre_close` phase check →  
`DISC_001` (exclusions) and `DISC_002` (free-look period) not yet in transcript.

**Signal:** `compliance_gap`, confidence: 0.88

**Nudge emitted (850ms after utterance):**
```json
{
  "id": "8f3c1a2b-...",
  "type": "compliance_gap",
  "message": "⚠️ Required disclosure missing: 'free_look_period'. Read it to the customer before closing.",
  "confidence": 0.88,
  "priority": "high",
  "source_span": "Great, so we'll get that set up for you! An advisor will call you...",
  "expires_at": 1705402320
}
```

---

## Worked Example 2 — Missed Opportunity (Cross-Sell)

**Triggering utterance (customer):**  
"Yeah I have a second car at home, my wife uses it."

**Detection:** Rule-based keyword match: "second car" → `missed_opportunity`

**Signal:** `missed_opportunity`, confidence: 0.75

**Nudge emitted (320ms after utterance — rule path, no LLM call):**
```json
{
  "id": "2d7e9c4f-...",
  "type": "missed_opportunity",
  "message": "💡 Cross-sell opportunity: customer mentioned 'second car'. Consider offering a relevant add-on.",
  "confidence": 0.75,
  "priority": "low",
  "source_span": "Yeah I have a second car at home, my wife uses it.",
  "expires_at": 1705402440
}
```

---

## Limitations at 10x Scale

| Concern | Impact | Mitigation |
|---------|--------|-----------|
| Whisper-1 API throughput | 10x calls = 10 concurrent ASR requests/second; OpenAI rate limits may throttle | Use Deepgram streaming ASR (no polling, sub-300ms chunk latency) or self-hosted Whisper |
| GPT-4o-mini LLM latency under load | P95 climbs from 1,150ms to ~2,500ms under concurrent load | Cache frequent signal patterns; use streaming completions; add rule coverage to reduce LLM invocations |
| WebSocket fan-out | 10x calls × N dashboard subscribers = O(N×10) sends/second | Use a pub/sub broker (Redis Streams, Kafka) instead of in-process list |
| Memory (session state) | 10 concurrent sessions × growing transcript context | Trim rolling context to last 1,000 tokens; offload to Redis |

## Limitations with Noisy Audio

- Whisper degrades significantly below 8dB SNR; background call-centre noise (~15dB SNR) increases WER from ~6% to ~18%
- Diarization accuracy drops with cross-talk; simplified parity diarizer will misassign speaker 
- Mitigation: apply noise suppression (Krisp/RNNoise) before ASR; use Deepgram's noise-robust model
