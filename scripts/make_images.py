"""Generate README images from the real scraped DB (run after a scrape).

Creates:
  docs/images/architecture.png — pipeline flow diagram
  docs/images/price-by-rating.png — avg price by star rating, from real data
  docs/images/books-by-category.png — top 10 categories by book count
"""
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "docs" / "images"
IMG.mkdir(parents=True, exist_ok=True)


def architecture():
    fig, ax = plt.subplots(figsize=(12, 2.6))
    ax.axis("off")
    ax.set_xlim(0, 12); ax.set_ylim(0, 2.6)
    steps = ["books.toscrape.com\n+ quotes.toscrape.com", "Scraper\nrequests + BS4\nrobots.txt • delay • retry",
             "SQLite\nbooks / quotes / runs", "CSV / JSON\nexports",
             "FastAPI\n/books • /stats • /runs", "Dashboard\n(table + chart)"]
    for i, s in enumerate(steps):
        x = 0.15 + i * 1.95
        ax.add_patch(plt.Rectangle((x, 0.6), 1.7, 1.3, fill=False, edgecolor="#2563eb", lw=2))
        ax.text(x + 0.85, 1.25, s, ha="center", va="center", fontsize=8.5)
        if i < len(steps) - 1:
            ax.annotate("", xy=(x + 1.95, 1.25), xytext=(x + 1.72, 1.25),
                        arrowprops=dict(arrowstyle="->", color="#2563eb", lw=1.8))
    ax.set_title("Auto Web Scraper — pipeline", fontsize=13, weight="bold")
    fig.tight_layout()
    fig.savefig(IMG / "architecture.png", dpi=150)
    plt.close(fig)


def charts():
    conn = sqlite3.connect(ROOT / "data" / "books.db")
    rows = conn.execute("SELECT rating, AVG(price), COUNT(*) FROM books GROUP BY rating ORDER BY rating").fetchall()
    if not rows:
        print("No data in DB — run a scrape first.")
        return
    ratings = [f"{r[0]}★" for r in rows]
    avg = [round(r[1], 2) for r in rows]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(ratings, avg, color="#2563eb")
    ax.set_ylim(0, 42)
    for i, v in enumerate(avg):
        ax.text(i, v + 1, f"£{v}", ha="center", fontsize=9)
    ax.set_xlabel("Star rating"); ax.set_ylabel("Average price (£)")
    ax.set_title("Average book price by star rating (real scraped data)")
    fig.tight_layout(); fig.savefig(IMG / "price-by-rating.png", dpi=150); plt.close(fig)

    cats = conn.execute("SELECT category, COUNT(*) FROM books GROUP BY category ORDER BY 2 DESC LIMIT 10").fetchall()
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.barh([c[0] for c in cats][::-1], [c[1] for c in cats][::-1], color="#16a34a")
    ax.set_xlabel("Books"); ax.set_title("Top 10 categories by book count (real scraped data)")
    fig.tight_layout(); fig.savefig(IMG / "books-by-category.png", dpi=150); plt.close(fig)
    conn.close()


if __name__ == "__main__":
    architecture()
    charts()
    print("Images written to", IMG)
