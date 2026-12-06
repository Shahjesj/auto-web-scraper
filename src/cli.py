"""CLI entry point: `python -m src.cli scrape --once` / `scrape --max-books 100`."""
import argparse

from .scheduler import run_once


def main():
    p = argparse.ArgumentParser(prog="auto-web-scraper", description="Scrape books + quotes, store in SQLite, export CSV/JSON.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scrape", help="Run a scrape now")
    s.add_argument("--once", action="store_true", help="Alias for a single run (default behaviour)")
    s.add_argument("--max-books", type=int, default=None, help="Limit books (e.g. 100 for a quick test)")
    s.add_argument("--max-quote-pages", type=int, default=10)
    args = p.parse_args()
    if args.cmd == "scrape":
        result = run_once(max_books=args.max_books, max_quote_pages=args.max_quote_pages)
        print(f"Done — run {result['run_id']}: {result['books_new']} new books, "
              f"{result['books_updated']} updated, {result['quotes_new']} new quotes, "
              f"{result['books_total']} books scraped this run.")


if __name__ == "__main__":
    main()
