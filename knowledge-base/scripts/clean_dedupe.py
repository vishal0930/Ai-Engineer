#!/usr/bin/env python3
"""
Cleans, normalizes, validates, and exact-deduplicates raw pipeline documents
readying them for the downstream chunking and embedding pipeline stage.
"""

import argparse
import hashlib
import json
import logging
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DocumentCleaner:
    """Production-ready record cleaner and validator."""
    
    def __init__(self, config: Optional[Dict] = None):
        """Initialize cleaning parameters and pipeline input/output paths."""
        self.config = {
            'input_file': 'data/raw/raw_records.jsonl',
            'output_dir': 'data/cleaned/',
            'output_file': 'clean_records.jsonl',
            'min_content_length': 50
        }
        if config:
            self.config.update(config)
            
        self.input_file = Path(self.config['input_file'])
        self.output_dir = Path(self.config['output_dir'])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.output_file = self.output_dir / self.config['output_file']
        
        # Track duplicate state across multiple source formats (HTML, PDF, DOCX)
        self.seen_hashes = set()
        
        logger.info(f"DocumentCleaner initialized with config: {self.config}")

    def _normalize_text_for_hash(self, text: str) -> str:
        """Normalize Unicode, collapse spaces, and drop line-breaks for comparison only."""
        if not text:
            return ""
        text = unicodedata.normalize("NFKC", text)
        text = text.replace("\r\n", " ").replace("\n", " ").replace("\t", " ")
        return " ".join(text.split()).strip()

    def _calculate_content_hash(self, normalized_text: str) -> str:
        """Compute structural SHA-256 string from standardized text."""
        return hashlib.sha256(normalized_text.encode('utf-8')).hexdigest()

    def _validate_record(self, record: Dict[str, Any]) -> bool:
        """Validate structure and ensure contents meet minimum length limits."""
        title = record.get('title', '')
        content = record.get('content', '')
        
        if not title or not title.strip():
            logger.warning(f"Validation failed: empty title (ID: {record.get('id')})")
            return False
            
        if not content or not content.strip():
            logger.warning(f"Validation failed: empty content (Title: {title})")
            return False
            
        cleaned_content = content.strip()
        if len(cleaned_content) < self.config['min_content_length']:
            logger.warning(
                f"Validation failed: content length ({len(cleaned_content)}) "
                f"under min threshold ({self.config['min_content_length']}) for '{title.strip()}'"
            )
            return False
            
        return True

    def clean_records(self) -> List[Dict[str, Any]]:
        """Filter records, compute content hashes, and remove duplicates."""
        if not self.input_file.exists():
            logger.error(f"Input file not found: {self.input_file}")
            return []
            
        cleaned_records = []
        records_processed = 0
        duplicates_removed = 0
        
        logger.info(f"Starting data cleaning on {self.input_file}")
        
        try:
            with open(self.input_file, 'r', encoding='utf-8') as f:
                for line_no, line in enumerate(f, 1):
                    if not line.strip():
                        continue
                        
                    records_processed += 1
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        logger.warning(f"Invalid JSON at line {line_no}")
                        continue
                        
                    # Validate record structure
                    if not self._validate_record(record):
                        continue
                    
                    # Compute content hash
                    normalized_cmp = self._normalize_text_for_hash(record['content'])
                    content_hash = self._calculate_content_hash(normalized_cmp)
                    
                    if content_hash in self.seen_hashes:
                        duplicates_removed += 1
                        logger.debug(f"Dropped duplicate record: {record.get('title')} (Hash: {content_hash[:8]})")
                        continue
                        
                    self.seen_hashes.add(content_hash)
                    
                    # Update metadata inline safely
                    if 'metadata' not in record or not isinstance(record['metadata'], dict):
                        record['metadata'] = {}
                        
                    record['metadata'].update({
                        'normalized': True,
                        'content_hash': content_hash,
                        'cleaned_at': datetime.now(timezone.utc).isoformat()
                    })
                    
                    cleaned_records.append(record)
                    
            logger.info(
                f"Cleaning run completed. Evaluated: {records_processed} | "
                f"Retained: {len(cleaned_records)} | "
                f"Duplicates blocked: {duplicates_removed}"
            )
            return cleaned_records
            
        except Exception as e:
            logger.error(f"Processing failed: {str(e)}")
            raise

    def save_records(self, records: List[Dict[str, Any]]) -> Path:
        """Write cleaned non-duplicated records to the target JSONL file."""
        try:
            with open(self.output_file, 'w', encoding='utf-8') as f:
                for record in records:
                    json.dump(record, f, ensure_ascii=False)
                    f.write('\n')
            logger.info(f"Saved {len(records)} cleaned records to {self.output_file}")
            return self.output_file
        except Exception as e:
            logger.error(f"Failed to save clean records: {str(e)}")
            raise


def main():
    """Parse command-line arguments and run the cleaning pipeline script."""
    parser = argparse.ArgumentParser(description="Clean, normalize, and exact-deduplicate raw ingest files.")
    parser.add_argument(
        '--input', 
        type=str, 
        default='data/raw/raw_records.jsonl',
        help='Path to the input raw_records.jsonl file'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default='data/cleaned/',
        help='Directory where the deduplicated output should be written'
    )
    args = parser.parse_args()
    
    config = {
        'input_file': args.input,
        'output_dir': args.output_dir
    }
    
    try:
        cleaner = DocumentCleaner(config)
        cleaned_dataset = cleaner.clean_records()
        
        if cleaned_dataset:
            cleaner.save_records(cleaned_dataset)
        else:
            logger.warning("No valid records found.")
            
    except Exception as e:
        logger.error(f"Execution failed: {e}")


if __name__ == "__main__":
    main()