"""Configuration for Auto Web Scraper."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("SCRAPER_DATA_DIR", BASE_DIR / "data"))
EXPORT_DIR = Path(os.environ.get("SCRAPER_EXPORT_DIR", BASE_DIR / "exports"))
DB_PATH = Path(os.environ.get("SCRAPER_DB", DATA_DIR / "books.db"))

BOOKS_BASE_URL = "https://books.toscrape.com/"
QUOTES_BASE_URL = "https://quotes.toscrape.com/"

USER_AGENT = (
    "AutoWebScraper/1.0 (portfolio project by Shakhar Deb; "
    "contact: shakhardeb2@gmail.com; respects robots.txt, 1 req/sec max)"
)
# Polite delay between requests (seconds). Books to Scrape asks for
# reasonable, human-like pacing — never hammer the site.
REQUEST_DELAY = float(os.environ.get("SCRAPER_DELAY", "0.5"))
REQUEST_TIMEOUT = int(os.environ.get("SCRAPER_TIMEOUT", "15"))
MAX_RETRIES = int(os.environ.get("SCRAPER_RETRIES", "3"))
