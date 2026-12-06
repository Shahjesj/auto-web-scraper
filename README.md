# Auto Web Scraper 📚

A polite, **scheduled** web scraper that automatically collects books and quotes,
stores them in SQLite, exports CSV/JSON, and serves them through a FastAPI
dashboard — built as a public Python portfolio project.

**Live result (verified 2026-12-06): 1,000 books + 100 quotes scraped, 9/9 tests passing.**

![Pipeline](docs/images/architecture.png)

## What it scrapes — and why it is legal

This project scrapes **only** these two sites:

| Site | What | Why it is OK to scrape |
|---|---|---|
| https://books.toscrape.com/ | 1,000 books — title, price, star rating, availability, category, URL | A sandbox site built *for* scraping practice. Fake/demo data only, no login, no paywall, no personal data. `robots.txt` allows all crawlers. |
| https://quotes.toscrape.com/ | 100 quotes — text, author, tags | The same project's quotes sandbox, built for scraping practice. |

It does **not** scrape real shops, social media, or any site that forbids it.
The scraper:

- checks `robots.txt` before every run and aborts if disallowed,
- identifies itself with a descriptive `User-Agent` (with a contact email),
- waits **0.5 s between requests** (configurable via `SCRAPER_DELAY`),
- retries failures with exponential backoff instead of hammering,
- never logs in, never bypasses anything, never collects personal data.

> ⚠️ Ethics note: scraping a site that forbids it in `robots.txt` or its terms,
> or scraping personal data, is out of scope for this project. Always check
> `robots.txt` and the site's terms first.

## Results from the real scrape

| Metric | Value |
|---|---|
| Books scraped | **1,000** (all 50 categories) |
| Quotes scraped | **100** (10 pages) |
| Average book price | **£35.07** |
| Price range | £10.00 – £59.99 |
| Largest category | Default — 152 books (yes, the demo site really names a category "Default"; "Add a comment" — 67 books — is another real one) |
| Rating split | 1★ 226 · 2★ 196 · 3★ 203 · 4★ 179 · 5★ 196 |

![Average price by rating](docs/images/price-by-rating.png)

![Top categories](docs/images/books-by-category.png)

## Quick start

```bash
git clone https://github.com/Shahjesj/auto-web-scraper.git
cd auto-web-scraper
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. Scrape once (full run: ~1000 books + 100 quotes, ~2 min)
python -m src.cli scrape
#    quick test run instead:
python -m src.cli scrape --max-books 100

# 2. Start the API + dashboard
uvicorn src.api:app --port 8000
#    open http://127.0.0.1:8000/  — search / filter the books, see the chart
```

## Automation — the "auto" part

```bash
# One scheduled run every 6 hours (runs immediately, then on schedule)
python -m src.scheduler --interval 6

# One run, then exit
python -m src.scheduler --once
```

Each run is logged in the `runs` table (started/finished, new/updated counts,
status, error). Re-runs only insert **new** books/quotes and update changed
prices — nothing is duplicated (books are deduplicated by URL, quotes by text).

Cron example (every day at 02:00):

```cron
0 2 * * * cd /path/to/auto-web-scraper && /path/to/auto-web-scraper/.venv/bin/python -m src.scheduler --once >> scraper.log 2>&1
```

## API

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok"}

curl "http://127.0.0.1:8000/books?search=python&limit=5"
curl "http://127.0.0.1:8000/books?category=Mystery&rating_min=4&limit=5"
curl http://127.0.0.1:8000/books/1
curl http://127.0.0.1:8000/stats
curl "http://127.0.0.1:8000/quotes?author=Einstein"
curl http://127.0.0.1:8000/runs
```

| Endpoint | Description |
|---|---|
| `GET /` | Dashboard — stats cards, price-by-rating chart, searchable book table |
| `GET /books?search=&category=&rating_min=&min_price=&max_price=&limit=&offset=` | Search / filter / paginate books |
| `GET /books/{id}` | One book |
| `GET /quotes?author=&limit=&offset=` | Quotes |
| `GET /stats` | Totals, average price, by rating, by category |
| `GET /runs` | Recent scrape runs |
| `GET /health` | Health check |

## Database schema

```sql
books(id, url UNIQUE, title, price, rating, availability, category, scraped_at)
quotes(id, text UNIQUE, author, tags, scraped_at)
runs(id, started_at, finished_at, books_new, books_updated, quotes_new, status, error)
```

Exports are written on every run to `exports/books.csv`, `exports/books.json`
and `exports/quotes.csv`. The database itself (`data/books.db`) is git-ignored —
run the scraper to regenerate it; the sample exports are produced by the same run.

## Tests

```bash
pytest -v            # 9 passed, 1 deselected (live smoke test)
pytest -m slow       # also run the live homepage smoke test
```

Tests use saved HTML fixtures in `tests/fixtures/` — parsing, pagination,
category extraction, DB insert/dedup, CSV/JSON export, run logging, and the
API (against a temporary test DB). They do **not** hit the live site, except
the one test marked `slow`.

## Folder structure

```
auto-web-scraper/
├── src/
│   ├── scraper.py     # fetching (retries/backoff), robots.txt, parsers
│   ├── db.py          # SQLite schema, upsert/dedup, run logging
│   ├── export.py      # CSV / JSON export
│   ├── scheduler.py   # run_once() + schedule-based auto runs
│   ├── cli.py         # `python -m src.cli scrape [--max-books N]`
│   ├── api.py         # FastAPI: /books, /quotes, /stats, /runs + dashboard
│   └── config.py      # URLs, delays, paths (env-overridable)
├── static/index.html  # dashboard (no build step, vanilla JS + canvas chart)
├── tests/             # pytest + HTML fixtures
├── scripts/make_images.py  # regenerates docs/images/*.png from the real DB
├── docs/images/       # pipeline diagram + charts from the real scrape
├── data/books.db      # generated by running the scraper (git-ignored)
└── exports/           # books.csv / books.json / quotes.csv (generated)
```

## Configuration

Copy `.env.example` to `.env` if you want to change the defaults:

```
SCRAPER_DELAY=0.5      # seconds between requests — be polite, keep >= 0.5
SCRAPER_TIMEOUT=15
SCRAPER_RETRIES=3
SCRAPER_DB=data/books.db
```

## Tech used

Python · Requests · BeautifulSoup (lxml) · SQLite · FastAPI · `schedule` ·
pytest · Matplotlib (README charts) · vanilla JS dashboard

## Author

**Shakhar Deb** — Python developer (FastAPI, Django, PostgreSQL, Docker, OpenCV,
Gemini AI). MCA, IGNOU (2025–2027). GitHub: [@Shahjesj](https://github.com/Shahjesj)
