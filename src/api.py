"""FastAPI app over the scraped SQLite data + static dashboard at /."""
import sqlite3
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR, DB_PATH
from .db import connect

app = FastAPI(title="Auto Web Scraper API", version="1.0.0",
              description="Books & quotes scraped from books.toscrape.com / quotes.toscrape.com")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.get("/")
def dashboard():
    return FileResponse(BASE_DIR / "static" / "index.html")


def _conn():
    return connect(DB_PATH)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/books")
def list_books(search: str = "", category: str = "", rating_min: int = 0,
               min_price: float = 0, max_price: float = 1000,
               limit: int = Query(20, le=100), offset: int = 0):
    conn = _conn()
    where, params = ["price BETWEEN ? AND ?", "rating >= ?"], [min_price, max_price, rating_min]
    if search:
        where.append("(title LIKE ? OR category LIKE ?)")
        params += [f"%{search}%", f"%{search}%"]
    if category:
        where.append("category = ?")
        params.append(category)
    q = " WHERE " + " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) c FROM books{q}", params).fetchone()["c"]
    rows = conn.execute(
        f"SELECT * FROM books{q} ORDER BY id LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()
    conn.close()
    return {"total": total, "limit": limit, "offset": offset, "books": [dict(r) for r in rows]}


@app.get("/books/{book_id}")
def get_book(book_id: int):
    conn = _conn()
    row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    conn.close()
    return dict(row) if row else {"error": "not found"}


@app.get("/quotes")
def list_quotes(author: str = "", limit: int = Query(20, le=100), offset: int = 0):
    conn = _conn()
    where, params = [], []
    if author:
        where.append("author LIKE ?")
        params.append(f"%{author}%")
    q = (" WHERE " + " AND ".join(where)) if where else ""
    total = conn.execute(f"SELECT COUNT(*) c FROM quotes{q}", params).fetchone()["c"]
    rows = conn.execute(f"SELECT * FROM quotes{q} ORDER BY id LIMIT ? OFFSET ?",
                        params + [limit, offset]).fetchall()
    conn.close()
    return {"total": total, "quotes": [dict(r) for r in rows]}


@app.get("/stats")
def stats():
    conn = _conn()
    total = conn.execute("SELECT COUNT(*) c FROM books").fetchone()["c"]
    avg = conn.execute("SELECT AVG(price) a FROM books").fetchone()["a"]
    by_rating = [dict(r) for r in conn.execute(
        "SELECT rating, COUNT(*) n, ROUND(AVG(price),2) avg_price FROM books GROUP BY rating ORDER BY rating")]
    by_category = [dict(r) for r in conn.execute(
        "SELECT category, COUNT(*) n FROM books GROUP BY category ORDER BY n DESC LIMIT 10")]
    quotes_total = conn.execute("SELECT COUNT(*) c FROM quotes").fetchone()["c"]
    conn.close()
    return {"total_books": total, "avg_price": round(avg or 0, 2),
            "total_quotes": quotes_total, "by_rating": by_rating, "by_category": by_category}


@app.get("/runs")
def runs(limit: int = Query(10, le=50)):
    conn = _conn()
    rows = conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return {"runs": [dict(r) for r in rows]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.api:app", host="0.0.0.0", port=8000, reload=True)
