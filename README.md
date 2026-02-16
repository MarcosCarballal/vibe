# Vacation Listings Comparison

Scrapes and compares vacation rental listings from Hotels.com, Airbnb, and VRBO.

## Setup

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

## Usage

```bash
# Scrape listings and save to listings_data.json
python scraper.py

# Enrich data with URL-derived names/neighborhoods
python enrich_data.py

# Generate comparison report
python report_generator.py
```

Output: `VACATION_LISTINGS_REPORT.md`
