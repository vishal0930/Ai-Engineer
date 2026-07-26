#!/usr/bin/env python3
"""
Detects and masks PII (emails, phone numbers, national ID numbers) in
record title and content fields before they are written to the clean store.
"""

import argparse
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# PII patterns
# ---------------------------------------------------------------------------
_PII_PATTERNS: List[Tuple[str, re.Pattern, str]] = [
    (
        "EMAIL",
        re.compile(
            r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
            re.IGNORECASE,
        ),
        "[EMAIL]",
    ),
    (
        "PHONE",
        re.compile(
            r"(?<!\d)"
            r"(\+?\d{1,3}[\s\-.]?)?"     # optional country code
            r"(\(?\d{2,4}\)?[\s\-.]?)"    # area code
            r"\d{3,4}[\s\-.]?"            # first block
            r"\d{3,4}"                    # second block
            r"(?!\d)",
            re.IGNORECASE,
        ),
        "[PHONE]",
    ),
    (
        "NID",
        re.compile(
            r"\b\d{2,4}[-\s]?\d{2,4}[-\s]?\d{2,6}[-\s]?\d{0,6}\b",
            re.IGNORECASE,
        ),
        "[NID]",
    ),
]


class PIIRedactor:
    """Applies regex-based PII masking to record title and content fields."""

    def __init__(self, config: Optional[Dict] = None):
        self.config = {
            "input_file": "data/cleaned/clean_records.jsonl",
            "output_dir": "data/cleaned/",
            "output_file": "pii_redacted_records.jsonl",
        }
        if config:
            self.config.update(config)

        self.input_file = Path(self.config["input_file"])
        self.output_dir = Path(self.config["output_dir"])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.output_file = self.output_dir / self.config["output_file"]

    # ------------------------------------------------------------------
    def _mask_text(self, text: str) -> Tuple[str, int]:
        """Return (masked_text, total_masks_applied)."""
        total = 0
        for _label, pattern, placeholder in _PII_PATTERNS:
            matches = pattern.findall(text)
            if matches:
                count = len(pattern.findall(text))
                text = pattern.sub(placeholder, text)
                total += count
        return text, total

    def redact_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Mask PII in title and content; annotate metadata."""
        masks_applied = 0

        title, t_masks = self._mask_text(record.get("title", ""))
        record["title"] = title
        masks_applied += t_masks

        content, c_masks = self._mask_text(record.get("content", ""))
        record["content"] = content
        masks_applied += c_masks

        if "metadata" not in record or not isinstance(record["metadata"], dict):
            record["metadata"] = {}

        record["metadata"].update(
            {
                "pii_redacted": True,
                "pii_masks": masks_applied,
                "pii_redacted_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        if masks_applied:
            logger.debug(
                f"Masked {masks_applied} PII value(s) in record: {record.get('id')}"
            )
        return record

    # ------------------------------------------------------------------
    def redact_file(self) -> List[Dict[str, Any]]:
        """Process all records in the input JSONL file."""
        if not self.input_file.exists():
            logger.error(f"Input file not found: {self.input_file}")
            return []

        redacted: List[Dict[str, Any]] = []
        total_masks = 0

        with open(self.input_file, "r", encoding="utf-8") as fh:
            for line_no, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON at line {line_no} — skipped")
                    continue

                record = self.redact_record(record)
                total_masks += record["metadata"].get("pii_masks", 0)
                redacted.append(record)

        logger.info(
            f"PII redaction complete. Records processed: {len(redacted)} | "
            f"Total PII masks applied: {total_masks}"
        )
        return redacted

    def save_records(self, records: List[Dict[str, Any]]) -> Path:
        """Write redacted records to JSONL."""
        with open(self.output_file, "w", encoding="utf-8") as fh:
            for record in records:
                json.dump(record, fh, ensure_ascii=False)
                fh.write("\n")
        logger.info(f"Saved {len(records)} redacted records to {self.output_file}")
        return self.output_file


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detect and mask PII in knowledge-base records."
    )
    parser.add_argument(
        "--input",
        type=str,
        default="data/cleaned/clean_records.jsonl",
        help="Path to the cleaned JSONL input file",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="data/cleaned/",
        help="Directory where the redacted output file will be written",
    )
    args = parser.parse_args()

    config = {"input_file": args.input, "output_dir": args.output_dir}
    redactor = PIIRedactor(config)
    records = redactor.redact_file()
    if records:
        redactor.save_records(records)
    else:
        logger.warning("No records were processed.")


if __name__ == "__main__":
    main()
