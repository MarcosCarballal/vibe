# accommodation-listing-differences

Scrape/parse vacation listing URLs (Airbnb + Expedia-group URLs) and generate a comparison report.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If you enable browser-based scraping, you may need Playwright browsers:

```bash
python -m playwright install chromium
```

## Run

Put URLs (one per line) in `urls.txt`, then:

```bash
python3 -m listing_diff --urls urls.txt --out-dir reports
```

Outputs:
- `reports/report.md`
- `reports/report.json`

## Notes

- Some Expedia-group sites (e.g. Hotels.com, Vrbo) may return HTTP 429 (“Bot or Not?”) in automated environments. In that case, the tool still extracts whatever it can from the URL parameters and reports the fetch as blocked.
