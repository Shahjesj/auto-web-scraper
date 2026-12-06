"""Run one scrape and record it; scheduler.py re-runs it on an interval.

Usage:
    python -m src.scheduler --once            # one run now
    python -m src.scheduler --interval 6      # every 6 hours, forever
    python -m src.scheduler --interval 24 --max-books 200
"""
import argparse
import logging
import time

import schedule

from . import db as dbmod
from .config import DB_PATH
from .export import export_all
from .scraper import make_session, scrape_books, scrape_quotes

log = logging.getLogger("auto_web_scraper.scheduler")


def run_once(db_path=DB_PATH, max_books=None, max_quote_pages=10) -> dict:
    """One full scrape: books + quotes, upsert into SQLite, export, log the run."""
    conn = dbmod.connect(db_path)
    run_id = dbmod.start_run(conn)
    session = make_session()
    books_new = books_updated = quotes_new = 0
    try:
        books = scrape_books(session, max_books=max_books)
        for b in books:
            if dbmod.upsert_book(conn, b) == "new":
                books_new += 1
            else:
                books_updated += 1
        quotes = scrape_quotes(session, max_pages=max_quote_pages)
        for q in quotes:
            if dbmod.upsert_quote(conn, q) == "new":
                quotes_new += 1
        conn.commit()
        paths = export_all(conn)
        dbmod.finish_run(conn, run_id, books_new, books_updated, quotes_new)
        log.info("Run %d done: %d new books, %d updated, %d new quotes",
                 run_id, books_new, books_updated, quotes_new)
        return {"run_id": run_id, "books_new": books_new, "books_updated": books_updated,
                "quotes_new": quotes_new, "books_total": len(books), "exports": paths}
    except Exception as exc:
        dbmod.finish_run(conn, run_id, books_new, books_updated, quotes_new,
                         status="failed", error=str(exc))
        log.exception("Scrape run %d failed", run_id)
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Auto Web Scraper — scheduled runs")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    parser.add_argument("--interval", type=float, default=6,
                        help="Hours between runs (default 6)")
    parser.add_argument("--max-books", type=int, default=None)
    args = parser.parse_args()

    if args.once:
        print(run_once(max_books=args.max_books))
        return

    log.info("Scheduler started: scraping every %s hour(s). Ctrl+C to stop.", args.interval)
    schedule.every(args.interval).hours.do(run_once, max_books=args.max_books)
    run_once(max_books=args.max_books)  # run immediately, then on schedule
    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
