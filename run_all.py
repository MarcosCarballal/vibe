#!/usr/bin/env python3
"""Run scraper, enrich, and report generation in sequence."""

import subprocess
import sys


def main():
    steps = [
        ("scraper.py", "Scraping listings..."),
        ("enrich_data.py", "Enriching data..."),
        ("report_generator.py", "Generating report..."),
    ]
    for script, msg in steps:
        print(f"\n==> {msg}")
        result = subprocess.run([sys.executable, script], cwd=".")
        if result.returncode != 0:
            print(f"Error running {script}")
            sys.exit(result.returncode)
    print("\nDone! See VACATION_LISTINGS_REPORT.md")


if __name__ == "__main__":
    main()
