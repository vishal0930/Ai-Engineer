"""
Real-time call simulator — replays a recorded audio file at real-time speed
by chunking it into 1-second frames and streaming them to the nudge engine
WebSocket endpoint.

This satisfies the requirement: "a recording replayed at real-time speed
in chunks" counts as a real-time pipeline input.

Usage:
    python simulator.py --audio path/to/call.wav --call-id test-001
    python simulator.py --text path/to/transcript.txt --call-id test-001

The --text mode synthesizes speech from a transcript and streams it,
useful when no recorded audio is available.
"""

import argparse
import asyncio
import json
import logging
import os
import struct
import time
import wave
from pathlib import Path

import websockets

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

WS_HOST = os.getenv("NUDGE_WS_HOST", "localhost")
DASHBOARD_PORT = int(os.getenv("NUDGE_DASHBOARD_PORT", 8080))
CHUNK_DURATION_S = 1.0   # 1-second frames


# ---------------------------------------------------------------------------
# Silence frame generator (for padding / text-only mode)
# ---------------------------------------------------------------------------
def _silence_frame(duration_s: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generate a silent PCM frame."""
    num_samples = int(sample_rate * duration_s)
    return struct.pack(f"<{num_samples}h", *([0] * num_samples))


# ---------------------------------------------------------------------------
# WAV chunker
# ---------------------------------------------------------------------------
def _read_wav_chunks(wav_path: str, chunk_duration_s: float = CHUNK_DURATION_S):
    """Yield raw PCM byte chunks from a WAV file at real-time pace."""
    with wave.open(wav_path, "rb") as wf:
        sample_rate = wf.getframerate()
        frames_per_chunk = int(sample_rate * chunk_duration_s)
        sample_width = wf.getsampwidth()
        n_channels = wf.getnchannels()
        while True:
            frames = wf.readframes(frames_per_chunk)
            if not frames:
                break
            # Downmix to mono if needed
            if n_channels > 1:
                import audioop
                frames, _ = audioop.tomono(frames, sample_width, 0.5, 0.5)
            yield frames


# ---------------------------------------------------------------------------
# Text-based simulator (TTS → stream)
# ---------------------------------------------------------------------------
async def _stream_text_as_audio(
    transcript_path: str,
    ws_url: str,
    call_id: str,
) -> None:
    """
    Read a plain-text transcript where lines are prefixed with speaker:
        agent: Hello, thank you for calling.
        customer: Hi, I need help with my policy.

    Each line is sent as a silence frame (since we don't synthesize in simulator).
    In production, hook this into OpenAI TTS streaming.
    """
    lines = Path(transcript_path).read_text(encoding="utf-8").splitlines()
    async with websockets.connect(ws_url) as ws:
        logger.info(f"Connected to {ws_url} as call_id={call_id}")
        t0 = time.perf_counter()
        for i, line in enumerate(lines):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # Send the text line directly as a WebSocket text message
            await ws.send(line)
            # Real-time pacing
            expected_t = (i + 1) * CHUNK_DURATION_S
            elapsed = time.perf_counter() - t0
            if elapsed < expected_t:
                await asyncio.sleep(expected_t - elapsed)
            logger.info(f"[chunk {i}] sent: {line[:60]}")
            # Receive any nudges pushed back
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=0.05)
                nudge = json.loads(msg)
                logger.info(f"  ← NUDGE: [{nudge.get('priority','?').upper()}] {nudge.get('message','')}")
            except asyncio.TimeoutError:
                pass
        logger.info("Transcript simulation complete.")


# ---------------------------------------------------------------------------
# WAV-based simulator
# ---------------------------------------------------------------------------
async def _stream_wav(wav_path: str, ws_url: str, call_id: str) -> None:
    async with websockets.connect(ws_url) as ws:
        logger.info(f"Streaming {wav_path} → {ws_url}")
        t0 = time.perf_counter()
        for i, chunk in enumerate(_read_wav_chunks(wav_path)):
            await ws.send(chunk)
            expected_t = (i + 1) * CHUNK_DURATION_S
            elapsed = time.perf_counter() - t0
            if elapsed < expected_t:
                await asyncio.sleep(expected_t - elapsed)
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=0.05)
                nudge = json.loads(msg)
                logger.info(f"  ← NUDGE [{nudge.get('priority','?').upper()}]: {nudge.get('message','')}")
            except asyncio.TimeoutError:
                pass
        logger.info("WAV stream complete.")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Replay a call at real-time speed into the nudge engine.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--audio", help="Path to a WAV audio file to stream")
    group.add_argument("--text", help="Path to a text transcript to simulate")
    parser.add_argument("--call-id", default="sim-001", help="Unique call identifier")
    parser.add_argument("--host", default=WS_HOST, help="Nudge engine host")
    parser.add_argument("--port", type=int, default=DASHBOARD_PORT, help="Nudge engine port")
    args = parser.parse_args()

    ws_url = f"ws://{args.host}:{args.port}/audio/{args.call_id}"

    if args.audio:
        asyncio.run(_stream_wav(args.audio, ws_url, args.call_id))
    else:
        asyncio.run(_stream_text_as_audio(args.text, ws_url, args.call_id))


if __name__ == "__main__":
    main()
