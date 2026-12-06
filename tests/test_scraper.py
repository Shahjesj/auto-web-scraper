"""Tests — all offline except the marked live smoke test. Run: pytest -v"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import db as dbmod
from src.export import export_all
from src.scraper import (
    next_page_url, parse_book_card, parse_books_page,
    parse_categories, parse_quotes_page,
)

FIX = Path(__file__).parent / "fixtures"
BASE = "https://books.toscrape.com/catalogue/page-1.html"


def test_parse_books_page():
    books = parse_books_page((FIX / "sample_books.html").read_text(), "Poetry", BASE)
    assert len(books) == 2
    assert books[0]["title"] == "A Light in the Attic"
    assert books[0]["price"] == 51.77
    assert books[0]["rating"] == 3
    assert books[0]["availability"] == "In stock"
    assert books[0]["url"].endswith("a-light-in-the-attic_1000/index.html")
    assert books[1]["rating"] == 1


def test_parse_categories():
    cats = parse_categories((FIX / "sample_books.html").read_text())
    assert ("Travel", "https://books.toscrape.com/catalogue/category/books/travel_2/index.html") in cats
    assert len(cats) == 2


def test_next_page_url():
    assert next_page_url((FIX / "sample_books.html").read_text(), BASE) == \
        "https://books.toscrape.com/catalogue/page-2.html"
    assert next_page_url("<html></html>", BASE) is None


def test_parse_quotes_page():
    quotes = parse_quotes_page((FIX / "sample_quotes.html").read_text())
    assert len(quotes) == 2
    assert quotes[0]["author"] == "Albert Einstein"
    assert quotes[0]["tags"] == ["change", "thinking"]
    assert quotes[1]["text"].startswith("“It is our choices")


def test_db_upsert_dedup(tmp_path):
    conn = dbmod.connect(tmp_path / "t.db")
    book = {"url": "https://x/b1", "title": "Book One", "price": 10.0,
            "rating": 4, "availability": "In stock", "category": "Travel"}
    assert dbmod.upsert_book(conn, book) == "new"
    assert dbmod.upsert_book(conn, {**book, "price": 12.0}) == "updated"
    n = conn.execute("SELECT COUNT(*) c FROM books").fetchone()["c"]
    assert n == 1  # same URL = one row, price updated
    assert conn.execute("SELECT price FROM books").fetchone()[0] == 12.0
    conn.close()


def test_db_quote_dedup(tmp_path):
    conn = dbmod.connect(tmp_path / "t.db")
    q = {"text": "Hello world", "author": "A", "tags": ["x"]}
    assert dbmod.upsert_quote(conn, q) == "new"
    assert dbmod.upsert_quote(conn, q) == "updated"
    assert conn.execute("SELECT COUNT(*) c FROM quotes").fetchone()["c"] == 1
    conn.close()


def test_export_csv_json(tmp_path):
    conn = dbmod.connect(tmp_path / "t.db")
    dbmod.upsert_book(conn, {"url": "https://x/b1", "title": "Book One", "price": 10.0,
                             "rating": 4, "availability": "In stock", "category": "Travel"})
    dbmod.upsert_quote(conn, {"text": "Hi", "author": "A", "tags": ["x"]})
    conn.commit()
    paths = export_all(conn, tmp_path / "out")
    assert paths["books_csv"].exists()
    assert "Book One" in paths["books_csv"].read_text()
    data = json.loads(paths["books_json"].read_text())
    assert data["books"][0]["title"] == "Book One"
    assert data["quotes"][0]["author"] == "A"
    conn.close()


def test_run_logging(tmp_path):
    conn = dbmod.connect(tmp_path / "t.db")
    rid = dbmod.start_run(conn)
    dbmod.finish_run(conn, rid, books_new=5, quotes_new=2)
    row = conn.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
    assert row["status"] == "completed" and row["books_new"] == 5
    conn.close()


def test_api_books_and_stats(tmp_path, monkeypatch):
    # Point the API at a small test DB, not the real one.
    from fastapi.testclient import TestClient
    import src.api as api
    conn = dbmod.connect(tmp_path / "api.db")
    dbmod.upsert_book(conn, {"url": "https://x/b1", "title": "Python Book", "price": 20.0,
                             "rating": 5, "availability": "In stock", "category": "Travel"})
    conn.commit(); conn.close()
    monkeypatch.setattr(api, "DB_PATH", tmp_path / "api.db")
    client = TestClient(api.app)
    assert client.get("/health").json() == {"status": "ok"}
    books = client.get("/books").json()
    assert books["total"] == 1 and books["books"][0]["title"] == "Python Book"
    assert client.get("/books?search=Python").json()["total"] == 1
    assert client.get("/books?search=zzz").json()["total"] == 0
    stats = client.get("/stats").json()
    assert stats["total_books"] == 1 and stats["avg_price"] == 20.0
    assert client.get("/").status_code == 200


@pytest.mark.slow
def test_live_smoke_books_homepage():
    """Optional live check — run with: pytest -m slow. Skipped by default."""
    import requests
    r = requests.get("https://books.toscrape.com/", timeout=15,
                     headers={"User-Agent": "AutoWebScraper/1.0 test"})
    assert r.status_code == 200 and "Books to Scrape" in r.text
