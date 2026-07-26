#!/usr/bin/env python3
"""
Extracts text from DOCX files and converts them into the same schema
as the web scraper and PDF parser, ensuring pipeline consistency.
"""

import argparse
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

import docx
from docx.opc.exceptions import PackageNotFoundError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DocxParser:
    """Production-ready DOCX parser with error handling and structured output."""
    
    def __init__(self, config: Optional[Dict] = None):
        """Initialize the parser with configuration settings."""
        self.config = {
            'input_dir': 'raw_sources/',
            'output_dir': 'data/raw/'
        }
        if config:
            self.config.update(config)
        
        self.input_dir = Path(self.config['input_dir'])
        self.output_dir = Path(self.config['output_dir'])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"DocxParser initialized with config: {self.config}")
    
    def _generate_id(self, filepath: Path) -> str:
        """Generate a stable unique ID based on the filename and size to avoid collisions."""
        hash_input = f"{filepath.name}_{filepath.stat().st_size}"
        file_hash = hashlib.sha256(hash_input.encode('utf-8')).hexdigest()
        return f"docx_{file_hash[:12]}"
    
    def _validate_docx(self, filepath: Path) -> bool:
        """Validate DOCX file before processing."""
        if not filepath.exists():
            logger.error(f"File not found: {filepath}")
            return False
        
        if filepath.suffix.lower() != '.docx':
            logger.debug(f"Skipping non-DOCX file: {filepath.name}")
            return False
            
        if filepath.stat().st_size == 0:
            logger.warning(f"Empty DOCX file: {filepath.name}")
            return False
            
        try:
            _ = docx.Document(filepath)
            return True
        except PackageNotFoundError:
            logger.warning(f"Corrupted or invalid OOXML package wrapper: {filepath.name}")
            return False
        except Exception as e:
            logger.warning(f"Could not open or parse DOCX structure ({str(e)}): {filepath.name}")
            return False
            
    def _extract_content(self, filepath: Path) -> Optional[Dict[str, Any]]:
        """Extract paragraph text and structural metrics from a valid DOCX file."""
        try:
            doc = docx.Document(filepath)
            text_content = []
            paragraph_count = 0
            
            for paragraph in doc.paragraphs:
                paragraph_count += 1
                text = paragraph.text
                if text and text.strip():
                    text_content.append(text.strip())
                    
            content = ' '.join(text_content)
            content = ' '.join(content.split())  # Normalize whitespaces
            
            title = filepath.stem.replace('_', ' ').replace('-', ' ').title()
                
            return {
                'title': title,
                'content': content,
                'paragraph_count': paragraph_count
            }
        except Exception as e:
            logger.error(f"Error reading docx structural layers inside {filepath.name}: {e}")
            return None

    def parse_file(self, filepath: Path) -> Optional[Dict[str, Any]]:
        """Parse a single DOCX file and return structured record."""
        if not self._validate_docx(filepath):
            return None
            
        extracted = self._extract_content(filepath)
        if not extracted:
            return None
            
        content = extracted['content']
        if not content or not content.strip() or len(content) < 50:
            logger.warning(f"Insufficient text content extracted from {filepath.name}")
            return None
            
        return {
            'id': self._generate_id(filepath),
            'source': 'docx',
            'domain': None,
            'url': None,
            'title': extracted['title'],
            'content': content,
            'language': 'en',
            'crawl_time': datetime.now(timezone.utc).isoformat(),
            'metadata': {
                'parser': 'python-docx',
                'paragraph_count': extracted['paragraph_count'],
                'source_format': 'docx'
            }
        }
        
    def parse_directory(self) -> List[Dict[str, Any]]:
        """Parse all DOCX files in the input directory."""
        records = []
        docx_files = sorted({
            *self.input_dir.glob('*.docx'),
            *self.input_dir.glob('*.DOCX')
        })
        
        if not docx_files:
            logger.warning(f"No DOCX files found in {self.input_dir}")
            return records
            
        logger.info(f"Found {len(docx_files)} DOCX files to process")
        
        for i, filepath in enumerate(docx_files, 1):
            logger.info(f"Processing [{i}/{len(docx_files)}]: {filepath.name}")
            record = self.parse_file(filepath)
            if record:
                records.append(record)
                
        return records

    def save_records(self, records: List[Dict[str, Any]], filename: str = "raw_records.jsonl") -> Path:
        """Save scraped records as JSONL."""
        filepath = self.output_dir / filename
        try:
            mode = 'a' if filepath.exists() else 'w'
            with open(filepath, mode, encoding='utf-8') as f:
                for record in records:
                    json.dump(record, f, ensure_ascii=False)
                    f.write('\n')
            logger.info(f"Saved {len(records)} DOCX data records to {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Failed to save records: {str(e)}")
            raise


def main():
    """Parse command-line arguments and run DOCX parser pipeline."""
    parser = argparse.ArgumentParser(description="Extract target DOCX knowledge pages for the RAG pipeline.")
    parser.add_argument(
        '--input', 
        type=str, 
        default='raw_sources/',
        help='Path to directory containing input DOCX assets'
    )
    args = parser.parse_args()
    
    input_path = Path(args.input)
    if not input_path.exists() or not input_path.is_dir():
        logger.error(f"Input directory not found or invalid: {input_path}")
        return

    docx_parser = DocxParser({'input_dir': input_path})
    records = docx_parser.parse_directory()
    
    if records:
        docx_parser.save_records(records)
    else:
        logger.warning("No DOCX records were successfully processed.")


if __name__ == "__main__":
    main()