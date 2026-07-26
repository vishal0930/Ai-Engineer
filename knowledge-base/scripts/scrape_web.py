#!/usr/bin/env python3
"""
Scrapes public knowledge pages and stores cleaned content
as JSONL records for the RAG pipeline.
"""

import argparse
import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class WebScraper:
    """Production-ready web scraper with error handling and retry logic."""
    
    def __init__(self, config: Optional[Dict] = None):
        """Initialize the scraper with configuration settings."""
        self.config = {
            'timeout': 30,
            'user_agent': 'KnowledgeBaseScraper/1.0',
            'max_retries': 3,
            'output_dir': 'data/raw/'
        }
        if config:
            self.config.update(config)
        
        self.output_dir = Path(self.config['output_dir'])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session = self._setup_session()
        self._robots_cache: Dict[str, RobotFileParser] = {}
        
        logger.info(f"WebScraper initialized with config: {self.config}")
    
    def _setup_session(self) -> requests.Session:
        """Configure requests session with a retry strategy."""
        session = requests.Session()
        session.headers.update({'User-Agent': self.config['user_agent']})
        
        retry_strategy = Retry(
            total=self.config['max_retries'],
            backoff_factor=1.0,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    def _is_allowed_by_robots(self, url: str) -> bool:
        """Check robots.txt rules before hitting the endpoint."""
        try:
            parsed_url = urlparse(url)
            base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
            
            if base_url not in self._robots_cache:
                rfp = RobotFileParser()
                rfp.set_url(f"{base_url}/robots.txt")
                rfp.read()
                self._robots_cache[base_url] = rfp
                
            return self._robots_cache[base_url].can_fetch(self.config['user_agent'], url)
        except Exception as e:
            logger.warning(f"Could not check robots.txt for {url}, defaulting to True: {e}")
            return True

    def _generate_id(self, url: str) -> str:
        """Generate a stable unique ID based on a SHA-256 hash of the URL."""
        url_hash = hashlib.sha256(url.encode('utf-8')).hexdigest()
        return f"web_{url_hash[:12]}"
    
    def _validate_url(self, url: str) -> bool:
        """Validate URL format and scheme."""
        try:
            parsed = urlparse(url)
            return all([parsed.scheme in ['http', 'https'], parsed.netloc])
        except Exception:
            return False
    
    def _fetch_page(self, url: str) -> Optional[requests.Response]:
        """Fetch page content with structural validations."""
        if not self._validate_url(url):
            logger.error(f"Invalid URL format: {url}")
            return None
            
        if not self._is_allowed_by_robots(url):
            logger.warning(f"Crawl forbidden by robots.txt: {url}")
            return None
        
        try:
            logger.info(f"Fetching URL: {url}")
            response = self.session.get(
                url,
                timeout=self.config['timeout'],
                allow_redirects=True
            )
            
            if response.status_code != 200:
                logger.warning(f"Unexpected status code {response.status_code} for {url}")
                return None
            
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type:
                logger.warning(f"Non-HTML content type: {content_type} for {url}")
                return None
            
            return response
            
        except requests.RequestException as e:
            logger.error(f"Request failed for {url}: {str(e)}")
            return None
    
    def _extract_content(self, html: str) -> Dict[str, str]:
        """Extract main content, language, and title from HTML, discarding boilerplate elements."""
        soup = BeautifulSoup(html, 'html.parser')
        
        # Remove code, UI, boilerplate, and media wrappers
        noise_tags = 'script, style, nav, header, footer, aside, noscript, svg, form, iframe'
        for element in soup.select(noise_tags):
            element.decompose()
        
        title = soup.title.string.strip() if soup.title and soup.title.string else "No Title"
        
        html_tag = soup.find("html")
        lang = "en"
        if html_tag and html_tag.get("lang"):
            lang = html_tag.get("lang").split('-')[0].strip().lower()
        
        content = None
        selectors = [
            'main', 'article', '[role="main"]', '[role="article"]', 
            '.main-content', '.content', '.markdown-body', '#content', 'section#content'
        ]
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                content = element.get_text(separator=' ', strip=True)
                if len(content) > 100:
                    break
        
        if not content or len(content) < 100:
            body = soup.find('body')
            content = body.get_text(separator=' ', strip=True) if body else soup.get_text(separator=' ', strip=True)
        
        return {
            'title': title,
            'content': ' '.join(content.split()),
            'language': lang
        }
    
    def scrape_single(self, url: str, source_type: str = "website") -> Optional[Dict[str, Any]]:
        """Scrape a single URL and return structured data."""
        try:
            response = self._fetch_page(url)
            if not response:
                return None
            
            extracted = self._extract_content(response.text)
            content = extracted['content']
            
            if not content or not content.strip() or len(content) < 50:
                logger.warning(f"Insufficient text content extracted from {url}")
                return None
            
            return {
                'id': self._generate_id(url),
                'source': source_type,
                'domain': urlparse(url).netloc,
                'url': url,
                'title': extracted['title'],
                'content': content,
                'language': extracted['language'],
                'crawl_time': datetime.now(timezone.utc).isoformat(),
                'metadata': {
                    'scraper_version': '1.0.0',
                    'status_code': response.status_code,
                    'encoding': response.encoding or 'utf-8'
                }
            }
        except Exception as e:
            logger.error(f"Error scraping {url}: {str(e)}")
            return None
            
    def scrape(self, urls: List[str], source_type: str = "website") -> List[Dict[str, Any]]:
        """Scrape multiple URLs."""
        records = []
        for url in urls:
            record = self.scrape_single(url, source_type)
            if record:
                records.append(record)
                logger.info(f"Successfully scraped: {url}")
            
            # Rate limit politely, skipping unnecessary sleep execution at the absolute end
            if url != urls[-1]:
                time.sleep(1)
            
        return records
    
    def save_records(self, records: List[Dict[str, Any]], filename: str = "raw_records.jsonl") -> Path:
        """Save scraped records as JSONL."""
        filepath = self.output_dir / filename
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                for record in records:
                    json.dump(record, f, ensure_ascii=False)
                    f.write('\n')
            logger.info(f"Saved {len(records)} raw documents to {filepath}. Note: This output feeds chunk_and_embed.py.")
            return filepath
        except Exception as e:
            logger.error(f"Failed to save records: {str(e)}")
            raise


def main():
    """Parse command-line arguments and run scraper pipeline."""
    parser = argparse.ArgumentParser(description="Scrape target knowledge pages for the RAG pipeline.")
    parser.add_argument(
        '--input', 
        type=str, 
        default='raw_sources/websites.txt',
        help='Path to text file containing target URLs separated by newlines'
    )
    args = parser.parse_args()
    
    input_path = Path(args.input)
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        return
        
    with open(input_path, 'r', encoding='utf-8') as f:
        urls = [line.strip() for line in f if line.strip() and not line.startswith('#')]
        
    if not urls:
        logger.warning("No URLs found.")
        return

    scraper = WebScraper()
    records = scraper.scrape(urls)
    
    if records:
        scraper.save_records(records)
    else:
        logger.warning("No records were successfully processed.")


if __name__ == "__main__":
    main()