"""Export the SQLite data to CSV / JSON."""
import csv
import json
from pathlib import Path

from .config import EXPORT_DIR


def export_all(conn, export_dir: Path = EXPORT_DIR) -> dict[str, Path]:
    export_dir = Path(export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)
    books = [dict(r) for r in conn.execute("SELECT * FROM books ORDER BY id")]
    quotes = [dict(r) for r in conn.execute("SELECT * FROM quotes ORDER BY id")]

    csv_path = export_dir / "books.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "title", "url", "price", "rating", "availability", "category", "scraped_at"])
        w.writeheader()
        w.writerows(books)

    json_path = export_dir / "books.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"books": books, "quotes": quotes}, f, indent=2, ensure_ascii=False)

    quotes_csv = export_dir / "quotes.csv"
    with open(quotes_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "text", "author", "tags", "scraped_at"])
        w.writeheader()
        w.writerows(quotes)

    return {"books_csv": csv_path, "books_json": json_path, "quotes_csv": quotes_csv}
