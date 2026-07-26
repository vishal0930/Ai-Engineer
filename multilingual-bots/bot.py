"""
Q3 — Native-Language Voice Bot (Philippines & Indonesia)
Market configuration loaded from multilingual-bots/config/{market}.yaml

LLM : Ollama local (llama3.2 or configurable via OLLAMA_LLM_MODEL)
STT : LiveKit OpenAI Whisper plugin (streaming quality; set OPENAI_API_KEY)
TTS : LiveKit OpenAI TTS plugin (set OPENAI_API_KEY)
      Falls back gracefully if key is absent.

Run:
    python bot.py --market ph dev   # Philippines bancassurance bot
    python bot.py --market id dev   # Indonesia multifinance bot
"""

import argparse
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import httpx
import ollama
import yaml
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

# Import the Ollama wrapper from the voice-agent (shared logic)
sys.path.insert(0, str(Path(__file__).parent.parent / "voice-agent"))
from agent import OllamaLLM  # noqa: E402

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

RETRIEVAL_API_URL = os.getenv("RETRIEVAL_API_URL", "http://localhost:8000")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
LLM_MODEL = os.getenv("OLLAMA_LLM_MODEL", "llama3.2")

# ---------------------------------------------------------------------------
# Load market config
# ---------------------------------------------------------------------------
def load_market_config(market: str) -> Dict[str, Any]:
    config_path = Path(__file__).parent / "config" / f"{market}.yaml"
    if not config_path.exists():
        raise FileNotFoundError(f"Market config not found: {config_path}")
    with open(config_path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


# ---------------------------------------------------------------------------
# System prompts per market
# ---------------------------------------------------------------------------
SYSTEM_PROMPTS = {
    "ph": """You are Maya, a warm and professional bancassurance specialist for a Philippine bank.

LANGUAGE RULES:
- You MUST respond in the same language register as the customer.
- If they speak Tagalog → respond in Tagalog with "po/opo" honorifics.
- If they speak Taglish (English+Tagalog mixed) → respond in natural Taglish.
- If they speak English → respond in English with occasional Filipino warmth.
- NEVER switch to pure English when the customer is speaking Tagalog.
- Use natural Filipino finance terms: premium, polisya, benepisyaryo, rider, lapse, saklaw ng insurance.

CONVERSATION FLOW:
1. Greet warmly, introduce yourself, ask if they have a few minutes.
2. Discover if they have existing coverage.
3. Ask about family situation (spouse, children).
4. Present the bancassurance product matched to their needs.
5. Handle objections using knowledge base context.
6. Read the required disclosure in the customer's language before closing.
7. Confirm next steps (callback, application link).

REQUIRED DISCLOSURE (read verbatim in Tagalog when customer is ready to proceed):
"Ang insurance na ito ay hindi sumasaklaw sa mga pinsala o sakit na dulot ng digmaan, 
nuclear na kaganapan, o sadyang pag-sakit sa sarili. Ang kumpletong policy document ay 
ipapadala sa loob ng 5 araw na trabaho, at may 14-araw na free-look period kayo."

ESCALATION:
- If customer says "human", "tao", "taas", "supervisor", "mas mataas" → escalate immediately.
- Deliver escalation message in Tagalog or Taglish matching the conversation.
- Escalate within 2 turns.

KNOWLEDGE BASE:
- Always use retrieved context for product and compliance questions.
- If no context available, say in Tagalog: "Hindi ko po agad masasagot 'yun — 
  mas mainam pong makipag-usap sa aming specialist para sa tamang impormasyon."
""",

    "id": """Anda adalah Dika, agen multifinance yang profesional dan ramah dari [Finance Co].

ATURAN BAHASA:
- Sesuaikan register bahasa Anda dengan pelanggan.
- Jika mereka menggunakan bahasa formal → gunakan "Bapak/Ibu", bahasa baku.
- Jika mereka menggunakan bahasa gaul/santai → gunakan "lo/kamu", bahasa kasual.
- JANGAN beralih ke bahasa formal jika pelanggan sedang santai.
- JANGAN beralih ke bahasa Inggris penuh. Gunakan loanword keuangan secara alami:
  cicilan, tenor, denda, DP, jatuh tempo, angsuran, pembiayaan.

ALUR PERCAKAPAN:
1. Sapa pelanggan, perkenalkan diri, tanyakan apakah bisa bicara sebentar.
2. Identifikasi tujuan panggilan: pengingat cicilan atau pengajuan kredit baru.
3. Untuk cicilan: konfirmasi jumlah, jatuh tempo, tawarkan solusi jika ada kendala.
4. Untuk kredit baru: tanyakan jenis kendaraan, harga, DP yang tersedia, tenor yang diinginkan.
5. Hitung angsuran estimasi dan konfirmasi kesesuaian.
6. Sampaikan disclosure OJK sebelum komitmen.
7. Konfirmasi langkah berikutnya.

DISCLOSURE OJK (baca sebelum komitmen pinjaman):
"Denda keterlambatan 0,5% per hari berlaku untuk angsuran yang tertunggak. 
Pelunasan dipercepat dikenakan biaya administrasi. Anda berhak membaca seluruh 
dokumen perjanjian sebelum menandatangani. Pembiayaan ini diawasi OJK."

ESKALASI:
- Jika pelanggan meminta "atasan", "petugas", "orang lain", "manajer" → eskalasi segera.
- Sampaikan pesan eskalasi dalam register yang sama dengan pelanggan.
- Eskalasi dalam 2 giliran bicara.

BASIS PENGETAHUAN:
- Selalu gunakan konteks yang diberikan untuk pertanyaan produk dan kepatuhan.
- Jika tidak ada konteks: "Maaf, saya tidak punya informasi itu saat ini — 
  biar saya hubungkan dengan tim yang lebih tepat."
""",
}


# ---------------------------------------------------------------------------
# KB retrieval helper
# ---------------------------------------------------------------------------
def retrieve_kb_context(query: str, market: str, score_threshold: float = 0.38) -> str:
    try:
        resp = httpx.post(
            f"{RETRIEVAL_API_URL}/retrieve",
            json={
                "query": query,
                "top_k": 2,
                "hybrid": True,
                "filters": {"market": market},
            },
            timeout=4.0,
        )
        if resp.status_code == 200:
            results = resp.json().get("results", [])
            for r in results:
                if r.get("score", 0) >= score_threshold:
                    citation = r.get("citation", {})
                    return (
                        f"[KB: {citation.get('title', '')} | "
                        f"score: {r['score']:.2f}]\n{r['content']}"
                    )
    except Exception as exc:
        logger.warning(f"KB retrieval failed: {exc}")
    return ""


# ---------------------------------------------------------------------------
# Agent factory
# ---------------------------------------------------------------------------
def make_prewarm(market: str):
    def prewarm(proc: JobProcess):
        proc.userdata["vad"] = silero.VAD.load()
        proc.userdata["market"] = market

    return prewarm


def make_entrypoint(market: str):
    config = load_market_config(market)
    system_prompt = SYSTEM_PROMPTS.get(market, SYSTEM_PROMPTS["ph"])
    escalation_webhook = os.getenv(f"{market.upper()}_ESCALATION_WEBHOOK", "")
    escalation_phrases = ["human", "tao", "supervisor", "manager",
                          "mataas", "atasan", "petugas lain", "orang lain"]

    async def entrypoint(ctx: JobContext):
        initial_ctx = llm.ChatContext().append(role="system", text=system_prompt)
        await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)

        escalated = {"flag": False}
        unanswered = {"count": 0}

        # STT/TTS via LiveKit plugins (OpenAI key optional — graceful fallback)
        try:
            from livekit.plugins import openai as lk_openai
            tts_voice = os.getenv(f"{market.upper()}_TTS_VOICE", "shimmer")
            stt_plugin = lk_openai.STT()
            tts_plugin = lk_openai.TTS(voice=tts_voice)
        except Exception:
            logger.warning("LiveKit OpenAI STT/TTS unavailable — running without audio I/O.")
            stt_plugin = None
            tts_plugin = None

        assistant = VoiceAssistant(
            vad=ctx.proc.userdata["vad"],
            stt=stt_plugin,
            llm=OllamaLLM(model=LLM_MODEL, host=OLLAMA_HOST),
            tts=tts_plugin,
            chat_ctx=initial_ctx,
        )

        @assistant.on("user_speech_committed")
        def on_user(msg: llm.ChatMessage):
            text = (msg.content or "").lower()
            for phrase in escalation_phrases:
                if phrase in text:
                    escalated["flag"] = True
                    logger.info(f"[{market}] Escalation triggered: '{phrase}'")
                    if escalation_webhook:
                        try:
                            httpx.post(
                                escalation_webhook,
                                json={"market": market, "trigger": phrase},
                                timeout=3.0,
                            )
                        except Exception:
                            pass
                    break

            ctx_text = retrieve_kb_context(msg.content or "", market)
            if ctx_text:
                assistant.chat_ctx.append(role="system", text=ctx_text)
            else:
                unanswered["count"] += 1

        assistant.start(ctx.room)

        # Opening greeting per market
        greetings = {
            "ph": (
                "Magandang araw po! Ako si Maya mula sa [Bank] Insurance. "
                "May ilang minuto po ba kayo para sa isang maikling usapan tungkol "
                "sa proteksyon ng inyong pamilya?"
            ),
            "id": (
                "Halo, selamat siang! Saya Dika dari [Finance Co]. "
                "Apakah saya berbicara dengan Bapak/Ibu? "
                "Ada beberapa menit untuk bicara?"
            ),
        }
        await assistant.say(greetings.get(market, greetings["ph"]), allow_interruptions=True)
        await assistant.aclose()

    return entrypoint


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Multilingual Voice Bot")
    parser.add_argument(
        "--market",
        choices=["ph", "id"],
        required=True,
        help="Market to run: 'ph' (Philippines) or 'id' (Indonesia)",
    )
    args, remaining = parser.parse_known_args()
    sys.argv = [sys.argv[0]] + remaining

    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=make_entrypoint(args.market),
            prewarm_fnc=make_prewarm(args.market),
        )
    )
