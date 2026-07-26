"""
Q4 — Real-Time Nudge Engine

Accepts streaming audio via WebSocket, runs streaming ASR, extracts signals,
and emits actionable nudges to connected dashboard clients — all within the
latency SLA (P50 ≤ 3s, P95 ≤ 6s end-to-end from audio receipt to nudge delivery).

Architecture:
  WS /audio      ← receives raw PCM audio chunks from call
  WS /nudges     ← streams nudge JSON to dashboard / agent UI
  GET /health    ← liveness probe
  GET /summary   ← end-of-call summary

Run:
    python nudge_engine.py

Environment variables: see .env.example
"""

import asyncio
import json
import logging
import os
import time
import uuid
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from faster_whisper import WhisperModel

from signal_extractor import Segment, Signal, SignalExtractor

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
CONFIDENCE_THRESHOLD = float(os.getenv("NUDGE_CONFIDENCE_THRESHOLD", 0.60))
COOLDOWN_SECONDS = int(os.getenv("NUDGE_COOLDOWN_SECONDS", 30))
EXPIRY_SECONDS = int(os.getenv("NUDGE_EXPIRY_SECONDS", 120))
WS_PORT = int(os.getenv("NUDGE_WS_PORT", 8765))
ASR_PROVIDER = os.getenv("NUDGE_ASR_PROVIDER", "faster-whisper")
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")     # tiny/base/small/medium/large
DASHBOARD_PORT = int(os.getenv("NUDGE_DASHBOARD_PORT", 8080))

# Load Whisper model once at module level (shared across all sessions)
logger.info(f"Loading local Whisper model: {WHISPER_MODEL_SIZE} …")
_whisper_model = WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
logger.info("Whisper model ready.")


# ---------------------------------------------------------------------------
# Nudge model
# ---------------------------------------------------------------------------
@dataclass
class Nudge:
    id: str
    type: str                        # signal_type
    message: str                     # short human-readable recommendation
    confidence: float
    priority: str                    # "high" | "medium" | "low"
    source_span: str                 # triggering utterance excerpt
    expires_at: float                # Unix timestamp
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)
    reviewer_label: Optional[str] = None   # for post-call annotation

    def is_expired(self) -> bool:
        return time.time() > self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["expired"] = self.is_expired()
        return d


# ---------------------------------------------------------------------------
# Nudge message templates
# ---------------------------------------------------------------------------
def _build_nudge_message(signal: Signal) -> str:
    t = signal.signal_type
    meta = signal.metadata

    if t == "compliance_gap":
        risk = meta.get("risk_type", "")
        if risk == "risky_statement":
            return f"⚠️ Compliance risk: {meta.get('description', 'Avoid absolute guarantees.')} Rephrase before proceeding."
        label = meta.get("label", meta.get("disclosure_id", "required disclosure"))
        return f"⚠️ Required disclosure missing: '{label}'. Read it to the customer before closing."

    if t == "sentiment_negative":
        score = meta.get("frustration_score", 0.7)
        if score >= 0.85:
            return "🔴 Customer sounds very frustrated. Acknowledge their concern empathetically before continuing."
        return "🟡 Customer frustration detected. Slow down and acknowledge their concern."

    if t == "buying_signal":
        phrase = meta.get("buying_phrase", "")
        return f"🟢 Strong buying signal: '{phrase}'. This is a good moment to confirm next steps."

    if t == "missed_opportunity":
        hint = meta.get("cross_sell_hint", "")
        return f"💡 Cross-sell opportunity: customer mentioned '{hint}'. Consider offering a relevant add-on."

    if t == "intent_shift":
        return "ℹ️ Topic shift detected. Check if the customer has a new concern to address."

    return f"ℹ️ Signal detected ({t}). Review the conversation."


def _priority_for_signal(signal: Signal) -> str:
    if signal.signal_type in ("compliance_gap",):
        return "high"
    if signal.signal_type == "buying_signal":
        return "high"
    if signal.signal_type == "sentiment_negative":
        score = signal.metadata.get("frustration_score", 0.5)
        return "high" if score >= 0.85 else "medium"
    return "low"


# ---------------------------------------------------------------------------
# Call Session — per-connection state
# ---------------------------------------------------------------------------
class CallSession:
    def __init__(self, call_id: str):
        self.call_id = call_id
        self.extractor = SignalExtractor(use_llm=True)
        self.nudge_history: List[Nudge] = []
        self.suppressed_count: int = 0
        self.signal_type_counts: Dict[str, int] = defaultdict(int)
        self._last_nudge_time: Dict[str, float] = {}   # type → last emit timestamp
        self.latencies: List[float] = []               # end-to-end ms per chunk
        self.start_time = time.time()

    # ------------------------------------------------------------------
    # ASR (local faster-whisper)
    # ------------------------------------------------------------------
    async def transcribe_chunk(self, audio_bytes: bytes) -> Optional[str]:
        """Transcribe audio chunk using local Whisper model."""
        if not audio_bytes or len(audio_bytes) < 512:
            return None
        try:
            import tempfile
            import wave
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
            
            # Write raw PCM bytes as a proper WAV file with header
            with wave.open(tmp_path, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)          # 16-bit
                wav_file.setframerate(16000)       # 16kHz
                wav_file.writeframes(audio_bytes)
            
            # faster-whisper is synchronous; run in executor to avoid blocking
            import asyncio
            loop = asyncio.get_event_loop()
            segments, _ = await loop.run_in_executor(
                None,
                lambda: _whisper_model.transcribe(tmp_path, language="en")
            )
            
            # Collect all segment texts
            text_parts = [seg.text for seg in segments]
            os.unlink(tmp_path)
            
            result = " ".join(text_parts).strip()
            return result if result else None
        except Exception as exc:
            logger.error(f"ASR failed: {exc}")
            return None

    # ------------------------------------------------------------------
    # Diarization (simplified — production would use Pyannote or Deepgram)
    # ------------------------------------------------------------------
    def _diarize(self, text: str, chunk_index: int) -> str:
        """
        Simplified speaker assignment: alternates agent/customer by chunk parity.
        Production: use Deepgram diarization or Pyannote speaker segmentation.
        """
        return "agent" if chunk_index % 2 == 0 else "customer"

    # ------------------------------------------------------------------
    # Nudge gating (cooldown + confidence + deduplication)
    # ------------------------------------------------------------------
    def _should_emit(self, signal: Signal) -> bool:
        if signal.confidence < CONFIDENCE_THRESHOLD:
            logger.debug(
                f"Suppressed (confidence {signal.confidence:.2f} < {CONFIDENCE_THRESHOLD}): "
                f"{signal.signal_type}"
            )
            self.suppressed_count += 1
            return False

        now = time.time()
        last = self._last_nudge_time.get(signal.signal_type, 0)
        if now - last < COOLDOWN_SECONDS:
            logger.debug(
                f"Suppressed (cooldown {now - last:.0f}s < {COOLDOWN_SECONDS}s): "
                f"{signal.signal_type}"
            )
            self.suppressed_count += 1
            return False

        return True

    # ------------------------------------------------------------------
    # Process a single audio chunk end-to-end
    # ------------------------------------------------------------------
    async def process_chunk(
        self,
        audio_bytes: bytes,
        chunk_index: int,
    ) -> List[Nudge]:
        """
        Full pipeline: ASR → diarize → signal extract → nudge gate → emit.
        Returns list of nudges to push to clients.
        """
        t_audio_received = time.perf_counter()

        # ASR
        transcript = await self.transcribe_chunk(audio_bytes)
        t_asr_done = time.perf_counter()
        asr_latency = (t_asr_done - t_audio_received) * 1000

        if not transcript:
            return []

        # Diarization
        speaker = self._diarize(transcript, chunk_index)
        t_diar_done = time.perf_counter()

        segment = Segment(
            speaker=speaker,
            text=transcript,
            timestamp=time.time() - self.start_time,
            chunk_id=f"{self.call_id}::chunk_{chunk_index}",
        )

        # Broadcast transcript segment to dashboard
        await _broadcast_json({"type": "transcript", "speaker": speaker, "text": transcript})

        # Signal extraction
        signals = await self.extractor.extract(segment)
        t_extract_done = time.perf_counter()
        extract_latency = (t_extract_done - t_diar_done) * 1000

        # Build nudges
        nudges_to_emit: List[Nudge] = []
        for signal in signals:
            self.signal_type_counts[signal.signal_type] += 1

            if not self._should_emit(signal):
                continue

            nudge = Nudge(
                id=str(uuid.uuid4()),
                type=signal.signal_type,
                message=_build_nudge_message(signal),
                confidence=signal.confidence,
                priority=_priority_for_signal(signal),
                source_span=signal.source_span,
                expires_at=time.time() + EXPIRY_SECONDS,
                metadata={
                    **signal.metadata,
                    "asr_latency_ms": round(asr_latency, 1),
                    "signal_extraction_latency_ms": round(extract_latency, 1),
                    "chunk_id": segment.chunk_id,
                    "speaker": speaker,
                },
            )
            self._last_nudge_time[signal.signal_type] = time.time()
            self.nudge_history.append(nudge)
            nudges_to_emit.append(nudge)

        t_nudge_ready = time.perf_counter()
        e2e_ms = (t_nudge_ready - t_audio_received) * 1000
        self.latencies.append(e2e_ms)

        if nudges_to_emit:
            logger.info(
                f"[{self.call_id}] chunk={chunk_index} speaker={speaker} "
                f"signals={len(signals)} nudges={len(nudges_to_emit)} "
                f"e2e={e2e_ms:.0f}ms"
            )

        return nudges_to_emit

    # ------------------------------------------------------------------
    # Process a single text segment (bypassing ASR/diarization)
    # ------------------------------------------------------------------
    async def process_text_chunk(
        self,
        text_line: str,
        speaker: str,
        chunk_index: int,
    ) -> List[Nudge]:
        """
        Simulated text pipeline: bypass ASR and diarization.
        Returns list of nudges to push to clients.
        """
        t_received = time.perf_counter()

        segment = Segment(
            speaker=speaker,
            text=text_line,
            timestamp=time.time() - self.start_time,
            chunk_id=f"{self.call_id}::chunk_{chunk_index}",
        )

        # Broadcast transcript segment to dashboard
        await _broadcast_json({"type": "transcript", "speaker": speaker, "text": text_line})

        # Signal extraction
        t_start = time.perf_counter()
        signals = await self.extractor.extract(segment)
        t_extract_done = time.perf_counter()
        extract_latency = (t_extract_done - t_start) * 1000

        # Build nudges
        nudges_to_emit: List[Nudge] = []
        for signal in signals:
            self.signal_type_counts[signal.signal_type] += 1

            if not self._should_emit(signal):
                continue

            nudge = Nudge(
                id=str(uuid.uuid4()),
                type=signal.signal_type,
                message=_build_nudge_message(signal),
                confidence=signal.confidence,
                priority=_priority_for_signal(signal),
                source_span=signal.source_span,
                expires_at=time.time() + EXPIRY_SECONDS,
                metadata={
                    **signal.metadata,
                    "asr_latency_ms": 0.0,
                    "signal_extraction_latency_ms": round(extract_latency, 1),
                    "chunk_id": segment.chunk_id,
                    "speaker": speaker,
                },
            )
            self._last_nudge_time[signal.signal_type] = time.time()
            self.nudge_history.append(nudge)
            nudges_to_emit.append(nudge)

        t_nudge_ready = time.perf_counter()
        e2e_ms = (t_nudge_ready - t_received) * 1000
        self.latencies.append(e2e_ms)

        if nudges_to_emit:
            logger.info(
                f"[{self.call_id}] text chunk={chunk_index} speaker={speaker} "
                f"signals={len(signals)} nudges={len(nudges_to_emit)} "
                f"e2e={e2e_ms:.0f}ms"
            )

        return nudges_to_emit

    # ------------------------------------------------------------------
    # Call summary
    # ------------------------------------------------------------------
    def summary(self) -> Dict[str, Any]:
        lat = sorted(self.latencies)
        p50 = lat[len(lat) // 2] if lat else 0
        p95 = lat[int(len(lat) * 0.95)] if lat else 0
        return {
            "call_id": self.call_id,
            "duration_seconds": round(time.time() - self.start_time, 1),
            "p50_latency_ms": round(p50, 1),
            "p95_latency_ms": round(p95, 1),
            "total_nudges_emitted": len(self.nudge_history),
            "total_nudges_suppressed": self.suppressed_count,
            "signal_type_counts": dict(self.signal_type_counts),
            "ended_at": datetime.now(timezone.utc).isoformat(),
        }


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="Real-Time Nudge Engine", version="1.0.0")

# Active sessions and dashboard subscribers
_sessions: Dict[str, CallSession] = {}
_dashboard_clients: List[WebSocket] = []


async def _broadcast_json(data: Dict[str, Any]) -> None:
    """Push a JSON payload to all connected dashboard WebSocket clients."""
    dead: List[WebSocket] = []
    msg = json.dumps(data)
    for ws in _dashboard_clients:
        try:
            await ws.send_text(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        _dashboard_clients.remove(ws)


# ------------------------------------------------------------------
@app.websocket("/audio/{call_id}")
async def audio_ingestion(ws: WebSocket, call_id: str):
    """
    WebSocket endpoint that accepts raw audio chunks or text strings and processes them.
    """
    await ws.accept()
    session = CallSession(call_id)
    _sessions[call_id] = session
    chunk_index = 0
    logger.info(f"Audio stream started: call_id={call_id}")

    try:
        while True:
            # Receive ASGI message
            message = await asyncio.wait_for(ws.receive(), timeout=30.0)
            if "bytes" in message and message["bytes"]:
                audio_bytes = message["bytes"]
                nudges = await session.process_chunk(audio_bytes, chunk_index)
                chunk_index += 1
            elif "text" in message and message["text"]:
                text_data = message["text"].strip()
                # Skip comments, metadata blocks, results, and KB log lines
                if not text_data or text_data.startswith("#") or text_data.startswith("---") or text_data.startswith("**Result:") or text_data.startswith("**Date:") or text_data.startswith("**Duration:") or text_data.startswith("**Disposition:") or text_data.startswith("**Call ID:"):
                    continue
                if text_data.startswith("*(") or text_data.startswith("* ("):
                    continue

                # Parse speaker and text
                if text_data.startswith("**Aria:**"):
                    speaker = "agent"
                    text_line = text_data[len("**Aria:**"):].strip()
                elif text_data.startswith("**Caller:**"):
                    speaker = "customer"
                    text_line = text_data[len("**Caller:**"):].strip()
                elif text_data.startswith("agent:"):
                    speaker = "agent"
                    text_line = text_data[len("agent:"):].strip()
                elif text_data.startswith("customer:"):
                    speaker = "customer"
                    text_line = text_data[len("customer:"):].strip()
                else:
                    if ":" in text_data:
                        parts = text_data.split(":", 1)
                        speaker = "agent" if "aria" in parts[0].lower() else "customer"
                        text_line = parts[1].strip()
                    else:
                        speaker = "customer"
                        text_line = text_data

                nudges = await session.process_text_chunk(text_line, speaker, chunk_index)
                chunk_index += 1
            else:
                continue

            for nudge in nudges:
                # Send back to the caller
                await ws.send_text(json.dumps(nudge.to_dict()))
                # Broadcast to all dashboard subscribers
                await _broadcast_json(nudge.to_dict())

    except asyncio.TimeoutError:
        logger.info(f"Audio stream timed out: {call_id}")
    except WebSocketDisconnect:
        logger.info(f"Audio stream disconnected: {call_id}")
    except Exception as exc:
        logger.error(f"Audio stream error [{call_id}]: {exc}", exc_info=True)
    finally:
        summary = session.summary()
        logger.info(f"Call summary: {json.dumps(summary)}")
        # Push summary to dashboard clients
        await _broadcast_nudge.__func__ if False else None  # type: ignore
        for ws_client in _dashboard_clients:
            try:
                await ws_client.send_text(json.dumps({"type": "call_summary", **summary}))
            except Exception:
                pass


async def handle_nudge_ws(ws: WebSocket):
    """Dashboard clients subscribe here to receive live nudge push messages."""
    await ws.accept()
    _dashboard_clients.append(ws)
    logger.info(f"Dashboard client connected. Total: {len(_dashboard_clients)}")
    try:
        while True:
            await asyncio.sleep(30)  # keep-alive
    except WebSocketDisconnect:
        pass
    finally:
        if ws in _dashboard_clients:
            _dashboard_clients.remove(ws)
        logger.info(f"Dashboard client disconnected. Total: {len(_dashboard_clients)}")


@app.websocket("/nudges")
async def nudge_dashboard_ws(ws: WebSocket):
    await handle_nudge_ws(ws)


@app.websocket("/ws/nudges")
async def nudge_dashboard_ws_alias(ws: WebSocket):
    await handle_nudge_ws(ws)


@app.get("/health")
async def health():
    return JSONResponse({"status": "ok", "active_calls": len(_sessions)})


@app.get("/summary/{call_id}")
async def call_summary(call_id: str):
    session = _sessions.get(call_id)
    if not session:
        return JSONResponse(status_code=404, content={"error": "call_id not found"})
    return JSONResponse(session.summary())


@app.get("/nudges/{call_id}")
async def get_nudges(call_id: str, active_only: bool = False):
    """Polling endpoint — returns all (or only active) nudges for a call."""
    session = _sessions.get(call_id)
    if not session:
        return JSONResponse(status_code=404, content={"error": "call_id not found"})
    nudges = session.nudge_history
    if active_only:
        nudges = [n for n in nudges if not n.is_expired()]
    return JSONResponse({"call_id": call_id, "nudges": [n.to_dict() for n in nudges]})


@app.get("/dashboard")
async def serve_dashboard():
    """Serve the browser dashboard HTML."""
    dashboard_path = Path(__file__).parent / "dashboard" / "index.html"
    if dashboard_path.exists():
        return FileResponse(str(dashboard_path))
    return JSONResponse(
        status_code=404,
        content={"error": "Dashboard not found. See realtime-nudges/dashboard/index.html"},
    )


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    uvicorn.run("nudge_engine:app", host="0.0.0.0", port=DASHBOARD_PORT, reload=False)
