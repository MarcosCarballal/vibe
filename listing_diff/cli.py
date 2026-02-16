from __future__ import annotations

import argparse
from pathlib import Path

from rich.console import Console

from .parsers import parse_listing
from .reporting import write_report


def _read_urls(path: str) -> list[str]:
    p = Path(path)
    raw = p.read_text(encoding="utf-8").splitlines()
    urls: list[str] = []
    for line in raw:
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        urls.append(s)
    return urls


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Compare accommodation listings from URLs.")
    ap.add_argument("--urls", required=True, help="Path to text file containing URLs (one per line).")
    ap.add_argument("--out-dir", default="reports", help="Output directory for report.md/report.json.")
    ap.add_argument(
        "--use-browser",
        action="store_true",
        help="Use a real browser renderer (Playwright) for fetching HTML. Slower; may still be blocked on some sites.",
    )
    args = ap.parse_args(argv)

    console = Console()
    urls = _read_urls(args.urls)
    if not urls:
        console.print("[red]No URLs found.[/red]")
        return 2

    listings = []
    for i, url in enumerate(urls, start=1):
        console.print(f"[cyan]({i}/{len(urls)})[/cyan] Parsing {url}")
        listings.append(parse_listing(url, use_browser=args.use_browser))

    md_path, json_path = write_report(args.out_dir, urls, listings)
    console.print(f"[green]Wrote[/green] {md_path}")
    console.print(f"[green]Wrote[/green] {json_path}")
    return 0

