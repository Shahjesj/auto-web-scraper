"""
Auto Web Scraper — core scraper.

Legal / ethical note: this project scrapes ONLY
  * https://books.toscrape.com/  — a sandbox site built *for* scraping practice
  * https://quotes.toscrape.com/ — the same project's quotes sandbox
Both sites exist to be scraped, allow all crawlers in robots.txt, and
contain only fake/demo data. No login, no paywall, no personal data.
The scraper checks robots.txt, sends a descriptive User-Agent,
waits between requests, and retries with backoff instead of hammering.
"""
import logging
import re
import time
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from .config import (
    BOOKS_BASE_URL, QUOTES_BASE_URL, USER_AGENT,
    REQUEST_DELAY, REQUEST_TIMEOUT, MAX_RETRIES,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("auto_web_scraper")

RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def robots_allowed(base_url: str, session: requests.Session, path: str = "/") -> bool:
    """Return False only if robots.txt explicitly disallows this path."""
    try:
        rp = RobotFileParser()
        rp.set_url(urljoin(base_url, "/robots.txt"))
        rp.read()
        return rp.can_fetch(USER_AGENT, urljoin(base_url, path))
    except Exception as exc:  # robots.txt missing/unreachable -> be conservative, allow
        log.warning("Could not read robots.txt for %s (%s); proceeding", base_url, exc)
        return True


def fetch(session: requests.Session, url: str) -> str:
    """GET with retries + exponential backoff + polite delay."""
    last_exc = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            # books.toscrape.com serves UTF-8 but does not always declare it,
            # so requests guesses ISO-8859-1 and mangles ’ / “ ”. Force UTF-8.
            resp.encoding = "utf-8"
            time.sleep(REQUEST_DELAY)
            return resp.text
        except requests.RequestException as exc:
            last_exc = exc
            wait = 2 ** attempt
            log.warning("Fetch failed (%s) attempt %d/%d — retry in %ds", url, attempt, MAX_RETRIES, wait)
            time.sleep(wait)
    raise last_exc


# ---------------------------------------------------------------- parsing
def parse_book_card(article, category: str, page_url: str) -> dict:
    title = article.h3.a["title"].strip()
    rel = article.h3.a["href"]
    price_text = article.select_one("p.price_color").get_text(strip=True)
    price = float(re.sub(r"[^0-9.]", "", price_text))
    rating_classes = article.select_one("p.star-rating")["class"]
    rating = next((RATING_MAP[c] for c in rating_classes if c in RATING_MAP), None)
    availability = article.select_one("p.instock.availability").get_text(strip=True)
    return {
        "title": title,
        "url": urljoin(page_url, rel),
        "price": price,
        "rating": rating,
        "availability": availability,
        "category": category,
    }


def parse_books_page(html: str, category: str, page_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [parse_book_card(a, category, page_url) for a in soup.select("article.product_pod")]


def parse_categories(html: str, base_url: str = BOOKS_BASE_URL) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("ul.nav-list ul li a"):
        out.append((a.get_text(strip=True), urljoin(base_url, a["href"])))
    return out


def parse_quotes_page(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    quotes = []
    for div in soup.select("div.quote"):
        quotes.append({
            "text": div.select_one("span.text").get_text(strip=True),
            "author": div.select_one("small.author").get_text(strip=True),
            "tags": [t.get_text(strip=True) for t in div.select("div.tags a.tag")],
        })
    return quotes


def next_page_url(html: str, page_url: str) -> str | None:
    soup = BeautifulSoup(html, "lxml")
    nxt = soup.select_one("li.next a")
    return urljoin(page_url, nxt["href"]) if nxt else None


# ---------------------------------------------------------------- scraping
def scrape_books(session: requests.Session, max_pages: int | None = None,
                 max_books: int | None = None) -> list[dict]:
    """Scrape every category on books.toscrape.com (1000 books total)."""
    if not robots_allowed(BOOKS_BASE_URL, session):
        log.error("robots.txt disallows scraping %s — aborting", BOOKS_BASE_URL)
        return []
    books: list[dict] = []
    home = fetch(session, BOOKS_BASE_URL)
    for category, cat_url in parse_categories(home):
        url, pages = cat_url, 0
        while url:
            html = fetch(session, url)
            for book in parse_books_page(html, category, url):
                books.append(book)
                if max_books and len(books) >= max_books:
                    return books
            pages += 1
            if max_pages and pages >= max_pages:
                break
            url = next_page_url(html, url)
        log.info("Category %-20s done — %d books so far", category, len(books))
    return books


def scrape_quotes(session: requests.Session, max_pages: int = 10) -> list[dict]:
    if not robots_allowed(QUOTES_BASE_URL, session):
        log.error("robots.txt disallows scraping %s — aborting", QUOTES_BASE_URL)
        return []
    quotes: list[dict] = []
    url, pages = QUOTES_BASE_URL, 0
    while url and pages < max_pages:
        html = fetch(session, url)
        quotes.extend(parse_quotes_page(html))
        pages += 1
        url = next_page_url(html, url)
    return quotes
