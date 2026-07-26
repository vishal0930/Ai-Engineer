#!/usr/bin/env python3
"""
Extracts text from PDF files and converts them into the same schema
as the web scraper, ensuring pipeline consistency.
"""

import argparse
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

from PyPDF2 import PdfReader
from PyPDF2.errors import PdfReadError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PDFParser:
    """Production-ready PDF parser with error handling and structured output."""
    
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
        
        logger.info(f"PDFParser initialized with config: {self.config}")
    
    def _generate_id(self, filename: str) -> str:
        """Generate a stable unique ID based on a SHA-256 hash of the filename."""
        file_hash = hashlib.sha256(filename.encode('utf-8')).hexdigest()
        return f"pdf_{file_hash[:12]}"
    
    def _validate_pdf(self, filepath: Path) -> bool:
        """Validate PDF file before processing."""
        if not filepath.exists():
            logger.error(f"File not found: {filepath}")
            return False
        
        if filepath.suffix.lower() != '.pdf':
            logger.debug(f"Skipping non-PDF file: {filepath.name}")
            return False
            
        if filepath.stat().st_size == 0:
            logger.warning(f"Empty PDF file: {filepath.name}")
            return False
            
        try:
            with open(filepath, 'rb') as f:
                reader = PdfReader(f)
                if reader.is_encrypted:
                    logger.warning(f"Encrypted PDF (cannot read): {filepath.name}")
                    return False
                _ = len(reader.pages)
                return True
        except PdfReadError as e:
            logger.warning(f"Corrupted PDF ({str(e)}): {filepath.name}")
            return False
        except Exception as e:
            logger.warning(f"Invalid PDF ({str(e)}): {filepath.name}")
            return False
            
    def _extract_content(self, filepath: Path) -> Optional[Dict[str, Any]]:
        """Extract main raw text string and page metrics from a valid PDF file."""
        try:
            text_content = []
            title = None
            
            with open(filepath, 'rb') as f:
                reader = PdfReader(f)
                page_count = len(reader.pages)
                
                # Safely capture metadata properties inside the file stream context
                pdf_meta = reader.metadata
                if pdf_meta and '/Title' in pdf_meta:
                    title = pdf_meta['/Title']
                
                for i in range(page_count):
                    try:
                        page_text = reader.pages[i].extract_text()
                        if page_text and page_text.strip():
                            text_content.append(page_text.strip())
                    except Exception as e:
                        logger.warning(f"Failed text extraction on page {i+1} of {filepath.name}: {e}")
                        continue
                        
            content = ' '.join(text_content)
            content = ' '.join(content.split())  # Normalize whitespaces
            
            # Fallback to file name if document title metadata is missing or blank
            if not title or not title.strip():
                title = filepath.stem.replace('_', ' ').replace('-', ' ').title()
                
            return {
                'title': title,
                'content': content,
                'page_count': page_count
            }
        except Exception as e:
            logger.error(f"Error reading and extracting PDF structure for {filepath.name}: {e}")
            return None

    def parse_file(self, filepath: Path) -> Optional[Dict[str, Any]]:
        """Parse a single PDF file and return structured record."""
        if not self._validate_pdf(filepath):
            return None
            
        extracted = self._extract_content(filepath)
        if not extracted:
            return None
            
        content = extracted['content']
        if not content or not content.strip() or len(content) < 50:
            logger.warning(f"Insufficient text content extracted from {filepath.name}")
            return None
            
        return {
            'id': self._generate_id(filepath.name),
            'source': 'pdf',
            'domain': None,
            'url': None,
            'title': extracted['title'],
            'content': content,
            'language': 'en',
            'crawl_time': datetime.now(timezone.utc).isoformat(),
            'metadata': {
                'parser': 'pypdf',
                'page_count': extracted['page_count'],
                'source_format': 'pdf'
            }
        }
        
    def parse_directory(self) -> List[Dict[str, Any]]:
        """Parse all PDF files in the input directory."""
        records = []
        pdf_files = sorted(list(self.input_dir.glob('*.pdf')) + list(self.input_dir.glob('*.PDF')))
        pdf_files = list(set(pdf_files))  # Deduplicate path entries safely
        
        if not pdf_files:
            logger.warning(f"No PDF files found in {self.input_dir}")
            return records
            
        logger.info(f"Found {len(pdf_files)} PDF files to process")
        
        for i, filepath in enumerate(pdf_files, 1):
            logger.info(f"Processing [{i}/{len(pdf_files)}]: {filepath.name}")
            record = self.parse_file(filepath)
            if record:
                records.append(record)
                
        return records

    def save_records(self, records: List[Dict[str, Any]], filename: str = "raw_records.jsonl") -> Path:
        """Save scraped records as JSONL."""
        filepath = self.output_dir / filename
        try:
            # Append to existing records file generated by other components seamlessly
            mode = 'a' if filepath.exists() else 'w'
            with open(filepath, mode, encoding='utf-8') as f:
                for record in records:
                    json.dump(record, f, ensure_ascii=False)
                    f.write('\n')
            logger.info(f"Saved {len(records)} PDF data records to {filepath}. Note: This output feeds chunk_and_embed.py.")
            return filepath
        except Exception as e:
            logger.error(f"Failed to save records: {str(e)}")
            raise


def main():
    """Parse command-line arguments and run PDF parser pipeline."""
    parser = argparse.ArgumentParser(description="Extract target PDF knowledge pages for the RAG pipeline.")
    parser.add_argument(
        '--input', 
        type=str, 
        default='raw_sources/',
        help='Path to directory containing input PDF assets'
    )
    args = parser.parse_args()
    
    input_path = Path(args.input)
    if not input_path.exists() or not input_path.is_dir():
        logger.error(f"Input directory not found or invalid: {input_path}")
        return

    pdf_parser = PDFParser({'input_dir': input_path})
    records = pdf_parser.parse_directory()
    
    if records:
        pdf_parser.save_records(records)
    else:
        logger.warning("No PDF records were successfully processed.")


if __name__ == "__main__":
    main()