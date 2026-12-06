"""SQLite storage: books, quotes and scrape runs. Deduplication by URL/text."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    price REAL,
    rating INTEGER,
    availability TEXT,
    category TEXT,
    scraped_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT UNIQUE NOT NULL,
    author TEXT,
    tags TEXT,
    scraped_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    books_new INTEGER DEFAULT 0,
    books_updated INTEGER DEFAULT 0,
    quotes_new INTEGER DEFAULT 0,
    status TEXT DEFAULT 'running',
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_books_category ON books(category);
CREATE INDEX IF NOT EXISTS idx_books_rating ON books(rating);
CREATE INDEX IF NOT EXISTS idx_books_price ON books(price);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def upsert_book(conn, book: dict) -> str:
    """Insert or update a book. Returns 'new' or 'updated'."""
    cur = conn.execute("SELECT price, rating, availability FROM books WHERE url = ?", (book["url"],))
    row = cur.fetchone()
    conn.execute(
        """INSERT INTO books (url, title, price, rating, availability, category, scraped_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(url) DO UPDATE SET
             title=excluded.title, price=excluded.price, rating=excluded.rating,
             availability=excluded.availability, category=excluded.category,
             scraped_at=excluded.scraped_at""",
        (book["url"], book["title"], book.get("price"), book.get("rating"),
         book.get("availability"), book.get("category"), now_iso()),
    )
    if row is None:
        return "new"
    if row["price"] != book.get("price") or row["rating"] != book.get("rating"):
        return "updated"
    return "updated"


def upsert_quote(conn, quote: dict) -> str:
    cur = conn.execute("SELECT id FROM quotes WHERE text = ?", (quote["text"],))
    if cur.fetchone():
        return "updated"
    conn.execute(
        "INSERT INTO quotes (text, author, tags, scraped_at) VALUES (?, ?, ?, ?)",
        (quote["text"], quote.get("author"), ",".join(quote.get("tags", [])), now_iso()),
    )
    return "new"


def start_run(conn) -> int:
    cur = conn.execute("INSERT INTO runs (started_at) VALUES (?)", (now_iso(),))
    conn.commit()
    return cur.lastrowid


def finish_run(conn, run_id: int, books_new=0, books_updated=0, quotes_new=0,
               status="completed", error: Optional[str] = None):
    conn.execute(
        """UPDATE runs SET finished_at=?, books_new=?, books_updated=?,
           quotes_new=?, status=?, error=? WHERE id=?""",
        (now_iso(), books_new, books_updated, quotes_new, status, error, run_id),
    )
    conn.commit()
