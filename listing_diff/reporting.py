from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Listing, Report


def _fmt(v: Any) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        # Avoid noisy decimals for ints stored as float
        if abs(v - int(v)) < 1e-9:
            return str(int(v))
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def _money(currency: str | None, amount: float | None) -> str:
    if amount is None and currency is None:
        return "—"
    if amount is None:
        return f"— {currency or ''}".strip()
    cur = currency or ""
    if cur:
        return f"{cur} {amount:.2f}".rstrip("0").rstrip(".")
    return f"{amount:.2f}".rstrip("0").rstrip(".")


def build_markdown(report: Report) -> str:
    lines: list[str] = []
    lines.append("# Accommodation listing differences")
    lines.append("")
    lines.append(f"Generated: **{report.generated_at_utc}**")
    lines.append("")
    lines.append("## Side-by-side summary")
    lines.append("")
    lines.append(
        "| # | Source | Name | Dates | Guests | Location hint | Beds / Baths | Rating | Price | Fetch |"
    )
    lines.append("|---:|---|---|---|---:|---|---|---:|---|---|")

    for i, l in enumerate(report.listings, start=1):
        dates = "—"
        if l.check_in or l.check_out:
            dates = f"{l.check_in or '—'} → {l.check_out or '—'}"
        loc = l.neighborhood or l.destination or l.address or "—"
        beds_baths = "—"
        if l.bedrooms or l.beds or l.bathrooms:
            beds_baths = f"{_fmt(l.bedrooms)} br / {_fmt(l.beds)} beds / {_fmt(l.bathrooms)} baths"
        rating = _fmt(l.rating)
        if l.review_count is not None:
            rating = f"{rating} ({l.review_count})"
        price = "—"
        if l.price.total is not None or l.price.currency is not None:
            price = _money(l.price.currency, l.price.total)
        elif "top_dp" in l.price.raw:
            # URL-provided price hint (often present for Hotels/Vrbo)
            top_dp = l.price.raw.get("top_dp")
            top_cur = l.price.currency
            price = f"hint: {top_cur or ''} {top_dp}".strip()

        fetch = "—"
        if l.fetch.error:
            fetch = f"error: {l.fetch.error}"
        elif l.fetch.status_code is not None:
            fetch = f"{l.fetch.status_code}" + (" (blocked)" if l.fetch.blocked else "")
        lines.append(
            f"| {i} | {l.source} | [{(l.name or '—')}]({l.url}) | {dates} | {_fmt(l.guests)} | {loc} | {beds_baths} | {rating} | {price} | {fetch} |"
        )

    lines.append("")
    lines.append("## Key differences (high signal)")
    lines.append("")

    # Price range based on whatever totals/hints we have
    price_candidates: list[tuple[str, float]] = []
    for l in report.listings:
        if l.price.total is not None:
            price_candidates.append((l.name or l.url, l.price.total))
        else:
            top_dp = l.price.raw.get("top_dp")
            try:
                if top_dp is not None:
                    price_candidates.append((l.name or l.url, float(top_dp)))
            except Exception:
                pass
    if price_candidates:
        mn = min(price_candidates, key=lambda x: x[1])
        mx = max(price_candidates, key=lambda x: x[1])
        lines.append(f"- **Price spread (best-effort)**: lowest `{mn[1]}` vs highest `{mx[1]}` (note: mix of totals and URL hints depending on source/fetch).")
    else:
        lines.append("- **Price spread**: not available from fetched data.")

    blocked = [l for l in report.listings if l.fetch.blocked]
    if blocked:
        lines.append(f"- **Blocked sources**: {', '.join(sorted({l.source for l in blocked}))} returned bot-protection (HTTP 403/429) in this environment; report uses URL params only for those.")

    airbnbs = [l for l in report.listings if l.source == "airbnb"]
    if len(airbnbs) >= 2:
        rvals = [(l.name or l.url, l.rating or 0.0, l.review_count or 0) for l in airbnbs]
        best = max(rvals, key=lambda x: (x[1], x[2]))
        lines.append(f"- **Airbnb rating**: highest by extracted data is `{best[0]}` at `{best[1]}` with `{best[2]}` reviews (if available).")

    lines.append("")
    lines.append("## Per-listing details")
    lines.append("")
    for i, l in enumerate(report.listings, start=1):
        lines.append(f"### {i}. {l.name or 'Unnamed listing'} ({l.source})")
        lines.append("")
        lines.append(f"- **URL**: {l.url}")
        if l.property_id:
            lines.append(f"- **Property ID**: {l.property_id}")
        if l.check_in or l.check_out:
            lines.append(f"- **Dates**: {l.check_in or '—'} → {l.check_out or '—'}")
        if l.guests is not None:
            lines.append(f"- **Guests**: {l.guests}")
        if l.destination:
            lines.append(f"- **Destination (URL)**: {l.destination}")
        if l.address:
            lines.append(f"- **Address**: {l.address}")
        if l.lat is not None and l.lng is not None:
            lines.append(f"- **Coordinates**: {l.lat}, {l.lng}")
        if l.bedrooms or l.beds or l.bathrooms:
            lines.append(f"- **Rooms**: {_fmt(l.bedrooms)} br / {_fmt(l.beds)} beds / {_fmt(l.bathrooms)} baths")
        if l.rating is not None:
            lines.append(f"- **Rating**: {l.rating}" + (f" ({l.review_count} reviews)" if l.review_count is not None else ""))
        if l.price.total is not None or l.price.currency is not None:
            lines.append(f"- **Price (extracted)**: {_money(l.price.currency, l.price.total)}")
        if "top_dp" in l.price.raw:
            lines.append(f"- **Price hint (URL)**: {(l.price.currency or '')} {l.price.raw.get('top_dp')}".strip())
        if l.amenities:
            lines.append("- **Amenities (sample)**: " + ", ".join(l.amenities[:15]))
        if l.fetch.status_code is not None:
            lines.append(f"- **Fetch**: HTTP {l.fetch.status_code}" + (" (blocked)" if l.fetch.blocked else "") + f" via {l.fetch.fetched_via}")
        if l.fetch.error:
            lines.append(f"- **Fetch error**: {l.fetch.error}")
        if l.notes:
            lines.append("- **Notes**:")
            for n in l.notes:
                lines.append(f"  - {n}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_report(out_dir: str | Path, urls: list[str], listings: list[Listing]) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    report = Report(
        generated_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        urls=urls,
        listings=listings,
    )
    md = build_markdown(report)
    md_path = out / "report.md"
    json_path = out / "report.json"
    md_path.write_text(md, encoding="utf-8")
    json_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return md_path, json_path

