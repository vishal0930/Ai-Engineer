"""
Signal Extractor — classifies transcription segments into typed signals
that the NudgeEngine uses to generate actionable recommendations.

Signal types:
  - intent_shift        : topic change detected mid-call
  - compliance_gap      : required disclosure not yet made
  - sentiment_negative  : frustration / distress indicators
  - buying_signal       : purchase-intent phrases from customer
  - missed_opportunity  : cross-sell or upsell moment detected
"""

import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import ollama
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

COMPLIANCE_RULES_PATH = os.getenv(
    "COMPLIANCE_RULES_PATH",
    str(Path(__file__).resolve().parent / "config" / "compliance_rules.json"),
)


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------
@dataclass
class Segment:
    """One transcribed utterance with speaker label and timing."""
    speaker: str          # "agent" | "customer"
    text: str
    timestamp: float      # seconds from call start
    chunk_id: str         # correlates back to ASR chunk


@dataclass
class Signal:
    """Typed signal detected from a segment."""
    signal_type: str      # one of the five types above
    source_span: str      # triggering text excerpt
    confidence: float     # 0.0 – 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Compliance tracker
# ---------------------------------------------------------------------------
class ComplianceTracker:
    """Tracks which required disclosures have been made in this call."""

    def __init__(self, rules_path: str = COMPLIANCE_RULES_PATH):
        path = Path(rules_path)
        if path.exists():
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            self.disclosures = data.get("required_disclosures", [])
            self.risky_patterns = data.get("risky_statements", [])
        else:
            logger.warning(f"Compliance rules not found at {rules_path}; using empty set.")
            self.disclosures = []
            self.risky_patterns = []

        self._made: Set[str] = set()

    def observe(self, text: str) -> None:
        """Mark disclosures as made when their keywords appear in agent speech."""
        lower = text.lower()
        for disc in self.disclosures:
            if disc["id"] not in self._made:
                if any(kw in lower for kw in disc["required_text_keywords"]):
                    self._made.add(disc["id"])
                    logger.debug(f"Disclosure satisfied: {disc['id']} — {disc['label']}")

    def missing_for_phase(self, phase: str) -> List[Dict]:
        """Return disclosures required for a given phase that haven't been made yet."""
        return [
            d for d in self.disclosures
            if d["trigger_phase"] == phase and d["id"] not in self._made
        ]

    def check_risky(self, text: str) -> List[Dict]:
        """Return risky-statement rules triggered by the given text."""
        hits = []
        lower = text.lower()
        for rule in self.risky_patterns:
            if re.search(rule["pattern"], lower):
                hits.append(rule)
        return hits


# ---------------------------------------------------------------------------
# LLM-based signal classifier
# ---------------------------------------------------------------------------
_SIGNAL_SYSTEM_PROMPT = """You are a real-time call analysis engine.
Analyze the following call segment and classify it into zero or more signals.

Signal types (output only those that apply):
- intent_shift: customer changes topic significantly
- compliance_gap: required disclosure has NOT been made yet (based on context)
- sentiment_negative: customer expresses frustration, anger, or distress
- buying_signal: customer expresses intent to purchase or strong interest
- missed_opportunity: agent missed a cross-sell, upsell, or clarifying question

For each signal, return:
- signal_type
- source_span (exact phrase that triggered it, max 20 words)
- confidence (0.0–1.0)
- metadata (dict with any useful detail, e.g. frustration_score, disclosure_id, cross_sell_hint)

Return a JSON array. Return [] if no signals detected. No other text.
"""


class LLMSignalClassifier:
    """Uses a local Ollama LLM to detect nuanced signals from conversation segments."""

    def __init__(self, model: str = "llama3.2:3b"):
        self.client = ollama.AsyncClient(host=OLLAMA_HOST)
        self.model = model
        logger.info(f"LLMSignalClassifier using Ollama model: {model} at {OLLAMA_HOST}")

    async def classify(
        self,
        segment: Segment,
        call_context: str = "",
    ) -> List[Signal]:
        """Classify a segment and return detected signals."""
        user_content = (
            f"Speaker: {segment.speaker}\n"
            f"Utterance: {segment.text}\n"
            f"Call context so far: {call_context[-500:] if call_context else 'none'}"
        )
        t0 = time.perf_counter()
        try:
            resp = await self.client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": _SIGNAL_SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                options={"temperature": 0.1},
                format="json",
            )
            raw = resp.message.content or "[]"
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                parsed = parsed.get("signals", [])
            latency = round((time.perf_counter() - t0) * 1000, 1)
            logger.debug(f"Ollama signal extraction latency: {latency}ms")
            return [
                Signal(
                    signal_type=s.get("signal_type", "unknown"),
                    source_span=s.get("source_span", segment.text[:100]),
                    confidence=float(s.get("confidence", 0.5)),
                    metadata=s.get("metadata", {}),
                )
                for s in parsed
                if isinstance(s, dict)
            ]
        except Exception as exc:
            logger.error(f"Ollama signal classification failed: {exc}")
            return []


# ---------------------------------------------------------------------------
# Rule-based fast-path (no LLM needed for obvious patterns)
# ---------------------------------------------------------------------------
_SENTIMENT_KEYWORDS = [
    "frustrated", "angry", "ridiculous", "unacceptable", "terrible",
    "useless", "waste of time", "disappointed", "not happy", "upset",
    "annoyed", "this is absurd", "i've been waiting",
]
_BUYING_KEYWORDS = [
    "i'm interested", "sounds good", "i want to", "sign me up",
    "let's do it", "i'll take it", "how do i apply", "what do i need",
    "move forward", "enroll", "get started",
]
_CROSS_SELL_TRIGGERS = [
    "second car", "another vehicle", "my spouse", "my kids",
    "dental", "vision", "maternity", "life insurance",
    "business", "small business",
]


def rule_based_signals(segment: Segment) -> List[Signal]:
    """Fast rule-based checks that don't require an LLM call."""
    signals: List[Signal] = []
    lower = segment.text.lower()

    # Sentiment
    for kw in _SENTIMENT_KEYWORDS:
        if kw in lower:
            signals.append(
                Signal(
                    signal_type="sentiment_negative",
                    source_span=segment.text[:120],
                    confidence=0.80,
                    metadata={"frustration_score": 0.8, "keyword": kw},
                )
            )
            break

    # Buying signal (customer only)
    if segment.speaker == "customer":
        for kw in _BUYING_KEYWORDS:
            if kw in lower:
                signals.append(
                    Signal(
                        signal_type="buying_signal",
                        source_span=segment.text[:120],
                        confidence=0.85,
                        metadata={"buying_phrase": kw},
                    )
                )
                break

    # Missed cross-sell opportunity
    if segment.speaker == "customer":
        for trigger in _CROSS_SELL_TRIGGERS:
            if trigger in lower:
                signals.append(
                    Signal(
                        signal_type="missed_opportunity",
                        source_span=segment.text[:120],
                        confidence=0.75,
                        metadata={"cross_sell_hint": trigger},
                    )
                )
                break

    return signals


# ---------------------------------------------------------------------------
# Main extractor
# ---------------------------------------------------------------------------
class SignalExtractor:
    """Combines rule-based and LLM-based classification."""

    def __init__(self, use_llm: bool = True):
        self.compliance = ComplianceTracker()
        self.llm_classifier: Optional[LLMSignalClassifier] = None
        if use_llm:
            try:
                self.llm_classifier = LLMSignalClassifier(
                    model=os.getenv("NUDGE_LLM_MODEL", "llama3.2:3b")
                )
            except Exception as exc:
                logger.warning(f"LLM classifier disabled: {exc}")

        self._call_context = ""

    async def extract(self, segment: Segment) -> List[Signal]:
        """Extract all signals from a transcribed segment."""
        signals: List[Signal] = []

        # 1. Rule-based (fast)
        signals.extend(rule_based_signals(segment))

        # 2. Compliance tracking
        if segment.speaker == "agent":
            self.compliance.observe(segment.text)
            risky = self.compliance.check_risky(segment.text)
            for r in risky:
                signals.append(
                    Signal(
                        signal_type="compliance_gap",
                        source_span=segment.text[:150],
                        confidence=0.90,
                        metadata={
                            "rule_id": r["id"],
                            "description": r["description"],
                            "risk_type": "risky_statement",
                        },
                    )
                )

        # Check for missing pre-close disclosures when agent seems to be wrapping up
        wrap_up_phrases = ["thank you for your time", "we'll be in touch",
                           "advisor will call", "i'll send you"]
        if segment.speaker == "agent" and any(
            p in segment.text.lower() for p in wrap_up_phrases
        ):
            missing = self.compliance.missing_for_phase("pre_close")
            for disc in missing:
                signals.append(
                    Signal(
                        signal_type="compliance_gap",
                        source_span=segment.text[:100],
                        confidence=0.88,
                        metadata={
                            "disclosure_id": disc["id"],
                            "label": disc["label"],
                            "description": disc["description"],
                            "risk_type": "missing_disclosure",
                        },
                    )
                )

        # 3. LLM (deeper analysis for anything not caught by rules)
        if self.llm_classifier and not signals:
            llm_signals = await self.llm_classifier.classify(segment, self._call_context)
            signals.extend(llm_signals)

        # Update rolling context
        self._call_context += f"\n[{segment.speaker}]: {segment.text}"

        return signals
