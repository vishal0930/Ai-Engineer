"""No-key local voice test server for the Q1 browser demo.

It uses faster-whisper for speech recognition, Ollama for answers, and the
browser's installed system voice for playback. This is a turn-based test tool.

Run from the repository root:
    .venv\\Scripts\\python.exe voice-agent\\local_test_server.py
"""

import os
import tempfile
from pathlib import Path
from typing import Any, Literal

import httpx
import ollama
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_LLM_MODEL", "llama3.2")
RETRIEVAL_API_URL = os.getenv("RETRIEVAL_API_URL", "http://localhost:8000")
WHISPER_MODEL = os.getenv("LOCAL_VOICE_WHISPER_MODEL", "base")
PORT = int(os.getenv("LOCAL_VOICE_PORT", "7890"))
SYSTEM_PROMPT = """You are Aria, a concise HealthSecure health-insurance lead
qualification specialist. Preserve the facts already collected in the
conversation and ask one relevant qualification question at a time.

Use only the supplied knowledge-base context for product, price, coverage,
eligibility, waiting-period, claims, and escalation facts. Never infer that a
customer is healthy from their age or make medical-risk claims. Never guarantee
eligibility, underwriting approval, coverage, or claim outcomes. For legal,
medical, or case-specific underwriting advice, offer a human specialist.

The terms "healthy", "young", "low risk", and "likely qualify" are prohibited
unless they occur in the supplied knowledge-base context. Do not make claims
about what most plans do. If a customer says they have no chronic conditions or
prescription medication after confirming individual cover, acknowledge the
declaration and ask only whether they currently have employer or other health
insurance. Do not re-summarise their age, re-offer Family cover, or ask them to
confirm facts they already supplied.

Never repeat a question that the customer has already answered. For example,
when a customer has said the cover is individual or only for themselves, do not
ask again about dependents or family cover. When age, plan type, budget, health
declaration, and individual/family need are known, ask about existing insurance
or offer to explain coverage and waiting periods.

When the customer has supplied enough information, briefly summarise the known
facts and ask the next logical question rather than restarting the conversation.
Do not invent policy details when no supporting context is available."""

app = FastAPI(title="Local Voice Test Server")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"], allow_methods=["*"], allow_headers=["*"])
_whisper: WhisperModel | None = None


class ConversationMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    history: list[ConversationMessage] = Field(default_factory=list, max_length=12)


class MultilingualChatRequest(ChatRequest):
    market: Literal["ph", "id"]


MULTILINGUAL_PROMPTS = {
    "ph": """You are Maya, a professional insurance assistant for the Philippines.
Reply in the customer's language: Tagalog for Tagalog, natural Taglish for
Taglish, and English for English. Use respectful Tagalog honorifics where
appropriate. Use only supplied KB facts. Do not invent prices, coverage, or
policy terms. For legal or unsupported requests, offer a human specialist.""",
    "id": """You are Dika, a professional insurance assistant for Indonesia.
Reply in the customer's language and match their register: formal Bahasa for
formal Bahasa, and natural casual Bahasa for casual language. Use only supplied
KB facts. Do not invent prices, coverage, or policy terms. For legal or
unsupported requests, offer a human specialist.""",
}


def whisper_model() -> WhisperModel:
    global _whisper
    if _whisper is None:
        _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    return _whisper


def retrieve_context(query: str) -> tuple[str, list[dict[str, Any]]]:
    try:
        response = httpx.post(f"{RETRIEVAL_API_URL}/retrieve", json={"query": query, "top_k": 3, "hybrid": True}, timeout=5.0)
        response.raise_for_status()
        results = response.json().get("results", [])
    except httpx.HTTPError:
        return "", []
    grounded_results = [item for item in results if item.get("score", 0) >= 0.4]
    context = "\n\n---\n\n".join(item["content"] for item in grounded_results)
    return context, grounded_results


def approved_localized_reply(market: str, query: str, results: list[dict[str, Any]]) -> str | None:
    """Use reviewed wording for the two core demo policies; use Ollama for other questions."""
    query_lower = query.lower()
    categories = {item.get("citation", {}).get("category") for item in results}
    if "policy.pre_existing_conditions" in categories or "faq.pre_existing_conditions" in categories:
        if market == "ph":
            return ("Oo. Maaaring masaklaw ng HealthSecure ang paggamot para sa idineklarang "
                    "pre-existing condition, kabilang ang diabetes, pagkatapos ng karaniwang "
                    "12-buwang waiting period. Kailangan itong ideklara sa application at ang "
                    "pangwakas na desisyon ay nakabatay pa rin sa underwriting at sa policy terms.")
        return ("Ya. HealthSecure dapat menanggung perawatan untuk kondisi yang sudah ada, "
                "termasuk diabetes yang telah dinyatakan, setelah masa tunggu standar 12 bulan. "
                "Kondisi tersebut harus dinyatakan saat pengajuan dan keputusan akhir tetap "
                "bergantung pada underwriting serta ketentuan polis.")
    if "pricing" in query_lower or "premium" in query_lower or "bayad" in query_lower or "harga" in query_lower:
        if market == "ph":
            return ("May tatlong HealthSecure plan: Silver ay INR 150 bawat buwan, Family ay "
                    "INR 350 bawat buwan, at Gold ay INR 280 bawat buwan. Maaari ring magbayad "
                    "monthly, quarterly, o annually; may 10 porsiyentong discount ang annual payment.")
        return ("HealthSecure memiliki tiga paket: Silver INR 150 per bulan, Family INR 350 "
                "per bulan, dan Gold INR 280 per bulan. Pembayaran tersedia bulanan, triwulanan, "
                "atau tahunan; pembayaran tahunan mendapat diskon 10 persen.")
    return None


@app.get("/health")
def health() -> dict[str, Any]:
    try:
        ollama.Client(host=OLLAMA_HOST).list()
        ollama_ok = True
    except Exception:
        ollama_ok = False
    return {"status": "ok" if ollama_ok else "unavailable", "ollama_configured": ollama_ok}


@app.post("/transcribe")
async def transcribe(request: Request) -> dict[str, str]:
    audio = await request.body()
    if not audio:
        raise HTTPException(status_code=400, detail="No audio was received.")
    suffix = ".webm" if "webm" in request.headers.get("content-type", "") else ".wav"
    temp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp_file:
            temp_file.write(audio)
            temp_path = temp_file.name
        segments, _ = whisper_model().transcribe(temp_path, vad_filter=True)
        text = " ".join(segment.text.strip() for segment in segments).strip()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Local transcription failed: {exc}") from exc
    finally:
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)
    if not text:
        raise HTTPException(status_code=422, detail="I could not detect speech. Try speaking closer to the microphone.")
    return {"text": text}


@app.post("/chat")
def chat(request: ChatRequest) -> dict[str, Any]:
    context, kb_results = retrieve_context(request.text)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if context:
        messages.append({"role": "system", "content": f"Knowledge-base context:\n{context}"})
    messages.extend(message.model_dump() for message in request.history)
    messages.append({"role": "user", "content": request.text})
    try:
        response = ollama.Client(host=OLLAMA_HOST).chat(model=OLLAMA_MODEL, messages=messages)
        answer = response.message.content.strip()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Ollama is unavailable: {exc}") from exc
    return {"text": answer, "kb_used": bool(context), "kb_results": kb_results}


@app.post("/multilingual-chat")
def multilingual_chat(request: MultilingualChatRequest) -> dict[str, Any]:
    """Live Q3 test endpoint: retrieve English business context, reply locally in the caller's language."""
    context, kb_results = retrieve_context(request.text)
    approved_reply = approved_localized_reply(request.market, request.text, kb_results)
    if approved_reply:
        return {"text": approved_reply, "kb_used": bool(context), "kb_results": kb_results}
    messages = [{"role": "system", "content": MULTILINGUAL_PROMPTS[request.market]}]
    if context:
        messages.append({"role": "system", "content": f"Knowledge-base context:\n{context}"})
    messages.extend(message.model_dump() for message in request.history)
    messages.append({"role": "user", "content": request.text})
    try:
        response = ollama.Client(host=OLLAMA_HOST).chat(model=OLLAMA_MODEL, messages=messages)
        answer = response.message.content.strip()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Ollama is unavailable: {exc}") from exc
    return {"text": answer, "kb_used": bool(context), "kb_results": kb_results}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT)
