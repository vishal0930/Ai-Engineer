"""
Q1 — Knowledge-Grounded Health Insurance Lead Qualification Voice Agent
Built on LiveKit Agents with:
  - STT : OpenAI Whisper via LiveKit plugin (kept for real-time streaming quality)
  - LLM : Ollama local (llama3.2 or any model you have pulled)
  - TTS : OpenAI TTS via LiveKit plugin (kept — no good open-source streaming TTS yet)

The ONLY cloud dependency is LiveKit itself (signalling/WebRTC infra).
All reasoning is done locally via Ollama.

Run:
    python agent.py dev          # local dev with LiveKit sandbox
    python agent.py start        # production worker

Required env vars (see .env.example):
    OLLAMA_HOST, OLLAMA_LLM_MODEL
    LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET
    RETRIEVAL_API_URL
    ESCALATION_WEBHOOK_URL (optional)
    OPENAI_API_KEY (required for STT + TTS plugins via LiveKit)
"""

import json
import logging
import os
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
import ollama
from dotenv import load_dotenv
from livekit.agents import (
    AutoSubscribe,
    JobContext,
    JobProcess,
    WorkerOptions,
    cli,
    llm,
)
from livekit.agents.voice_assistant import VoiceAssistant
from livekit.plugins import silero

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
RETRIEVAL_API_URL = os.getenv("RETRIEVAL_API_URL", "http://localhost:8000")
SCORE_THRESHOLD = float(os.getenv("VOICE_AGENT_SCORE_THRESHOLD", 0.40))
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
LLM_MODEL = os.getenv("OLLAMA_LLM_MODEL", "llama3.2")
ESCALATION_WEBHOOK = os.getenv("ESCALATION_WEBHOOK_URL", "")
CRM_ENDPOINT = os.getenv("CRM_MOCK_ENDPOINT", "")
ELIGIBILITY_PATH = os.getenv(
    "ELIGIBILITY_RULES_PATH", "./config/eligibility_rules.json"
)

with open(ELIGIBILITY_PATH) as fh:
    ELIGIBILITY = json.load(fh)

ESCALATION_PHRASES = [p.lower() for p in ELIGIBILITY["rules"]["escalation_triggers"]]


# ---------------------------------------------------------------------------
# Ollama LLM wrapper for LiveKit Agents
# ---------------------------------------------------------------------------
class OllamaLLM(llm.LLM):
    """
    Thin wrapper around the Ollama Python client that implements
    LiveKit's llm.LLM interface so it plugs directly into VoiceAssistant.
    """

    def __init__(self, model: str = LLM_MODEL, host: str = OLLAMA_HOST):
        super().__init__()
        self._client = ollama.Client(host=host)
        self._model = model
        logger.info(f"OllamaLLM initialised: model={model} host={host}")

    def chat(
        self,
        *,
        chat_ctx: llm.ChatContext,
        fnc_ctx: Optional[llm.FunctionContext] = None,
    ) -> "OllamaChatStream":
        return OllamaChatStream(self._client, self._model, chat_ctx)


class OllamaChatStream(llm.LLMStream):
    """Streams tokens from Ollama chat completion."""

    def __init__(self, client: ollama.Client, model: str, chat_ctx: llm.ChatContext):
        super().__init__(chat_ctx=chat_ctx, fnc_ctx=None)
        self._client = client
        self._model = model
        self._chat_ctx = chat_ctx

    async def _run(self) -> None:
        messages = []
        for msg in self._chat_ctx.messages:
            role = msg.role
            content = msg.content or ""
            if role == llm.ChatRole.SYSTEM:
                messages.append({"role": "system", "content": content})
            elif role == llm.ChatRole.USER:
                messages.append({"role": "user", "content": content})
            elif role == llm.ChatRole.ASSISTANT:
                messages.append({"role": "assistant", "content": content})

        try:
            stream = self._client.chat(
                model=self._model,
                messages=messages,
                stream=True,
                options={"temperature": 0.3, "num_predict": 300},
            )
            for chunk in stream:
                delta = chunk.message.content or ""
                if delta:
                    self._event_ch.send_nowait(
                        llm.ChatChunk(
                            choices=[
                                llm.Choice(
                                    delta=llm.ChoiceDelta(
                                        role=llm.ChatRole.ASSISTANT,
                                        content=delta,
                                    )
                                )
                            ]
                        )
                    )
        except Exception as exc:
            logger.error(f"Ollama stream error: {exc}")


# ---------------------------------------------------------------------------
# Knowledge Base retrieval helper
# ---------------------------------------------------------------------------
def retrieve_from_kb(
    query: str, top_k: int = 3, filters: Optional[Dict] = None
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"query": query, "top_k": top_k, "hybrid": True}
    if filters:
        payload["filters"] = filters
    try:
        t0 = time.perf_counter()
        resp = httpx.post(
            f"{RETRIEVAL_API_URL}/retrieve",
            json=payload,
            timeout=5.0,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        if resp.status_code == 200:
            data = resp.json()
            results = data.get("results", [])
            logger.info(
                f"KB retrieve: query='{query[:50]}' "
                f"results={len(results)} latency={latency_ms}ms"
            )
            return {"results": results, "latency_ms": latency_ms, "ok": True}
        logger.error(f"Retrieval API returned {resp.status_code}")
    except Exception as exc:
        logger.error(f"Retrieval API unreachable: {exc}")
    return {"results": [], "latency_ms": 0, "ok": False}


def kb_context_block(query: str) -> str:
    data = retrieve_from_kb(query)

    if not data["ok"] or not data["results"]:
        return ""

    ctx = []

    for r in data["results"][:3]:
        if r.get("score", 0) < SCORE_THRESHOLD:
            continue

        c = r.get("citation", {})

        ctx.append(
            f"""
Source: {c.get("title", "KB")}
Category: {c.get("category", "")}
Similarity: {r.get("score", 0):.2f}

{r["content"]}
"""
        )

    if not ctx:
        return ""

    return "[Knowledge Base Context]\n\n" + "\n\n--------------------\n\n".join(ctx)

# ---------------------------------------------------------------------------
# Qualification state tracker
# ---------------------------------------------------------------------------
class QualificationState:
    def __init__(self):
        self.call_id = str(uuid.uuid4())
        self.age: Optional[int] = None
        self.coverage_type: Optional[str] = None
        self.dependants: Optional[int] = None
        self.budget_monthly: Optional[float] = None
        self.escalation_requested = False
        self.unanswered_count = 0
        self.disposition: Optional[str] = None
        self.started_at = datetime.now(timezone.utc).isoformat()

    def determine_disposition(self) -> str:
        rules = ELIGIBILITY["rules"]
        if self.escalation_requested or self.unanswered_count >= 3:
            return "escalate"
        if self.age is None:
            return "incomplete"
        if not (rules["age"]["min"] <= self.age <= rules["age"]["max"]):
            return "not_qualified"
        if (self.budget_monthly is not None
                and self.budget_monthly < rules["budget_min_usd_monthly"]):
            return "not_qualified"
        if (self.coverage_type
                and self.coverage_type not in rules["coverage_types_supported"]):
            return "not_qualified"
        return "qualified"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "call_id": self.call_id,
            "age": self.age,
            "coverage_type": self.coverage_type,
            "dependants": self.dependants,
            "budget_monthly": self.budget_monthly,
            "disposition": self.disposition,
            "started_at": self.started_at,
        }


# ---------------------------------------------------------------------------
# CRM + escalation helpers
# ---------------------------------------------------------------------------
def create_lead(state: QualificationState) -> None:
    if not CRM_ENDPOINT:
        logger.info(f"[Mock CRM] Lead created: {state.to_dict()}")
        return
    lead = {
        "lead_id": str(uuid.uuid4()),
        "phone": "***MASKED***",
        "qualification_status": state.disposition,
        "budget_range": f"${state.budget_monthly}/mo" if state.budget_monthly else "unknown",
        "coverage_type": state.coverage_type or "unknown",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        httpx.post(CRM_ENDPOINT, json=lead, timeout=3.0)
        logger.info(f"Lead created in CRM: {lead['lead_id']}")
    except Exception as exc:
        logger.warning(f"CRM POST failed: {exc}")


def fire_escalation_webhook(state: QualificationState, summary: str) -> None:
    if not ESCALATION_WEBHOOK:
        logger.info(f"[Mock Escalation] {summary}")
        return
    payload = {
        "call_id": state.call_id,
        "caller_number": "***MASKED***",
        "qualification_status": state.disposition,
        "summary": summary,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    try:
        httpx.post(ESCALATION_WEBHOOK, json=payload, timeout=3.0)
    except Exception as exc:
        logger.warning(f"Escalation webhook failed: {exc}")


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You are Aria, a professional health insurance lead qualification specialist.
Your job is to qualify callers for health insurance plans over the phone.

CONVERSATION FLOW:
1. Greet the caller warmly and introduce yourself.
2. Ask for their name (optional — don't push if declined).
3. Ask about their coverage needs: individual, family, or group?
4. Ask about the number of dependants (for family/group plans).
5. Ask for their age to check eligibility.
6. Ask about their approximate monthly budget for insurance.
7. Determine if they qualify and explain next steps.
8. If qualified, offer to have a specialist call them back with a quote.

KNOWLEDGE BASE USAGE:
- When answering questions about plans, prices, coverage, claims, or eligibility,
  use the [Knowledge Base Context] block provided in the conversation.
- If no context is provided, say: "I don't have that specific information right now,
  but I can connect you with a specialist who can help."
- Never invent prices, coverage details, or policy terms.

OBJECTION HANDLING:
- "Too expensive" → Use KB pricing FAQ context.
- "Already have insurance" → Acknowledge, explore gap/supplemental coverage.
- "I'll think about it" → Offer to schedule a callback.

ESCALATION:
- If the caller asks for a human, supervisor, or manager, say:
  "Absolutely, let me transfer you to one of our specialist advisors right away."
- Escalate within 2 conversational turns.

OUT-OF-SCOPE:
- Legal questions, investment advice, medical diagnoses →
  "That's outside what I can help with, but I can connect you with the right person."

RULES:
- Be warm, concise, and never pushy.
- Do not hardcode any policy details — rely on the Knowledge Base context only.
- Keep responses short — this is a phone call, not an essay.
"""


# ---------------------------------------------------------------------------
# Agent entry point
# ---------------------------------------------------------------------------
def prewarm(proc: JobProcess) -> None:
    proc.userdata["vad"] = silero.VAD.load()


def create_voice_io() -> tuple[Any, Any]:
    """Create the real STT/TTS providers required by a browser voice call.

    A no-op provider makes the WebRTC connection look healthy while discarding
    every spoken word and emitting no audio.  Fail explicitly instead, so the
    setup issue is visible before a user starts a call.
    """
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError(
            "Voice I/O is not configured: set OPENAI_API_KEY. "
            "The browser call requires live STT and TTS."
        )

    try:
        from livekit.plugins import openai as lk_openai
    except ImportError as exc:
        raise RuntimeError(
            "LiveKit's OpenAI voice plugin is not installed. "
            "Run `pip install -r requirements.txt` to install "
            "livekit-plugins-openai."
        ) from exc

    return (
        lk_openai.STT(),
        lk_openai.TTS(voice=os.getenv("VOICE_AGENT_TTS_VOICE", "nova")),
    )


async def entrypoint(ctx: JobContext) -> None:
    state = QualificationState()
    initial_ctx = llm.ChatContext().append(role="system", text=SYSTEM_PROMPT)
    stt_plugin, tts_plugin = create_voice_io()
    logger.info("Using LiveKit OpenAI STT/TTS plugins for audio I/O.")

    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)

    assistant = VoiceAssistant(
        vad=ctx.proc.userdata["vad"],
        stt=stt_plugin,
        llm=OllamaLLM(model=LLM_MODEL, host=OLLAMA_HOST),
        tts=tts_plugin,
        chat_ctx=initial_ctx,
    )

    @assistant.on("user_speech_committed")
    def on_user_speech(msg: llm.ChatMessage) -> None:
        text = (msg.content or "").lower()

        # Escalation detection
        for phrase in ESCALATION_PHRASES:
            if phrase in text:
                state.escalation_requested = True
                state.disposition = "escalate"
                logger.info(f"[{state.call_id}] Escalation: '{phrase}'")
                fire_escalation_webhook(state, f"Caller said: '{phrase}'")
                break

        # Slot extraction
        age_match = re.search(r"\b(1[8-9]|[2-6]\d)\b", text)
        if age_match and state.age is None:
            state.age = int(age_match.group())

        for ctype in ("family", "individual", "group"):
            if ctype in text and state.coverage_type is None:
                state.coverage_type = ctype
                break

        budget_match = re.search(r"\$?\s*(\d+)\s*(per month|a month|monthly|/mo)?", text)
        if budget_match and state.budget_monthly is None:
            state.budget_monthly = float(budget_match.group(1))

        # Inject KB context
        kb_ctx = kb_context_block(msg.content or "")
        if kb_ctx:
            assistant.chat_ctx.append(role="system", text=kb_ctx)
        else:
            state.unanswered_count += 1

    @assistant.on("agent_speech_committed")
    def on_agent_speech(msg: llm.ChatMessage) -> None:
        state.disposition = state.determine_disposition()
        if state.disposition in ("qualified", "not_qualified"):
            create_lead(state)

    assistant.start(ctx.room)
    await assistant.say(
        "Hello! Thank you for calling. My name is Aria, and I'm here to help you "
        "explore our health insurance options. This call may be recorded for quality "
        "purposes. May I ask what brings you in today?",
        allow_interruptions=True,
    )
    await assistant.aclose()


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm,
        )
    )
