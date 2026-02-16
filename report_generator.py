#!/usr/bin/env python3
"""
Vacation Listings Comparison Report Generator
Creates a comprehensive markdown report from scraped listing data.
"""

import json
from typing import Any


def load_listings(path: str = "listings_data.json") -> list[dict]:
    """Load scraped listing data from JSON file."""
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def safe_str(val: Any) -> str:
    """Safely convert value to string for display."""
    if val is None:
        return "N/A"
    if isinstance(val, (int, float)):
        return str(val)
    return str(val)


def generate_report(listings: list[dict]) -> str:
    """Generate a comprehensive markdown comparison report."""
    lines = []
    
    lines.append("# Vacation Listings Comparison Report")
    lines.append("")
    lines.append("**Barcelona, Spain | Aug 18-23, 2026 | 6 Adults**")
    lines.append("")
    lines.append("---")
    lines.append("")
    
    # Extract prices from URLs for comparison (more reliable than scraped)
    url_prices = {}
    for i, l in enumerate(listings):
        price = l.get("raw_data", {}).get("url_price_usd")
        if price:
            url_prices[i] = price
    
    # Summary table
    lines.append("## Executive Summary")
    lines.append("")
    lines.append("| # | Property | Source | Price (USD) | Neighborhood | Rating |")
    lines.append("|---|----------|--------|-------------|--------------|--------|")
    
    for i, listing in enumerate(listings):
        name = listing.get("name") or f"Listing {i+1}"
        if len(name) > 40:
            name = name[:37] + "..."
        source = listing.get("source", "?")
        
        # Price: prefer URL param, then scraped
        price_str = "N/A"
        if i in url_prices:
            price_str = f"${url_prices[i]:,}"
        elif listing.get("total_price"):
            price_str = listing["total_price"]
        elif listing.get("price"):
            price_str = listing["price"]
            
        neighborhood = listing.get("neighborhood") or "-"
        rating = safe_str(listing.get("rating"))
        
        lines.append(f"| {i+1} | {name} | {source} | {price_str} | {neighborhood} | {rating} |")
    
    lines.append("")
    lines.append("---")
    lines.append("")
    
    # Price comparison
    lines.append("## Price Comparison")
    lines.append("")
    
    priced = [(i, url_prices[i]) for i in url_prices]
    if priced:
        priced.sort(key=lambda x: x[1])
        cheapest = priced[0]
        most_expensive = priced[-1]
        
        lines.append(f"- **Cheapest**: Listing #{cheapest[0]+1} at **${cheapest[1]:,}** ({listings[cheapest[0]].get('name', 'N/A')[:50]})")
        lines.append(f"- **Most expensive**: Listing #{most_expensive[0]+1} at **${most_expensive[1]:,}** ({listings[most_expensive[0]].get('name', 'N/A')[:50]})")
        lines.append(f"- **Price range**: ${cheapest[1]:,} - ${most_expensive[1]:,} (${most_expensive[1] - cheapest[1]:,} spread)")
    else:
        lines.append("Price data extracted from page URLs. See individual listings for details.")
    
    lines.append("")
    lines.append("---")
    lines.append("")
    
    # Individual listing details
    lines.append("## Detailed Listing Information")
    lines.append("")
    
    for i, listing in enumerate(listings):
        lines.append(f"### {i+1}. {listing.get('name', f'Listing {i+1}')}")
        lines.append("")
        lines.append(f"- **Source**: {listing.get('source', 'N/A')}")
        lines.append(f"- **URL**: {listing.get('url', 'N/A')}")
        lines.append(f"- **Location**: {listing.get('location', 'N/A')}")
        lines.append(f"- **Neighborhood**: {listing.get('neighborhood', 'N/A')}")
        
        # Price
        price_info = []
        if i in url_prices:
            price_info.append(f"${url_prices[i]:,} total")
        if listing.get("price"):
            price_info.append(listing["price"])
        lines.append(f"- **Price**: {' | '.join(price_info) if price_info else 'N/A'}")
        
        # Ratings
        if listing.get("rating"):
            lines.append(f"- **Rating**: {listing['rating']}/10")
        if listing.get("review_count"):
            lines.append(f"- **Reviews**: {listing['review_count']:,}")
        
        # Capacity
        capacity_parts = []
        if listing.get("bedrooms"):
            capacity_parts.append(f"{listing['bedrooms']} bedrooms")
        if listing.get("bathrooms"):
            capacity_parts.append(f"{listing['bathrooms']} bathrooms")
        if listing.get("guests"):
            capacity_parts.append(f"{listing['guests']} guests")
        if capacity_parts:
            lines.append(f"- **Capacity**: {', '.join(capacity_parts)}")
        
        # Amenities
        if listing.get("amenities"):
            lines.append(f"- **Amenities**: {', '.join(listing['amenities'][:10])}")
            if len(listing['amenities']) > 10:
                lines.append(f"  - ...and {len(listing['amenities']) - 10} more")
        
        # Raw data / room info
        raw = listing.get("raw_data", {})
        if raw.get("room_info"):
            lines.append(f"- **Room type**: {raw['room_info']}")
        if raw.get("error"):
            err = raw["error"]
            if "ERR_HTTP2" in err:
                lines.append("- **Note**: Page could not load (possible anti-bot). Price from URL.")
            elif "timeout" in err.lower():
                lines.append("- **Note**: Page load timed out. Limited data available.")
            else:
                lines.append(f"- **Note**: {err[:200]}...")
        
        lines.append("")
    
    # Recommendations
    lines.append("---")
    lines.append("")
    lines.append("## Recommendations")
    lines.append("")
    
    if url_prices:
        # Budget pick
        budget_idx = min(url_prices, key=url_prices.get)
        lines.append(f"### Best Value")
        lines.append(f"**Listing #{budget_idx+1}** offers the lowest total price at ${url_prices[budget_idx]:,}.")
        lines.append("")
        
        # By neighborhood
        by_neighborhood = {}
        for i, l in enumerate(listings):
            hood = l.get("neighborhood") or "Unknown"
            if hood not in by_neighborhood:
                by_neighborhood[hood] = []
            by_neighborhood[hood].append((i, url_prices.get(i, float('inf'))))
        
        lines.append("### By Neighborhood")
        for hood, items in sorted(by_neighborhood.items()):
            items_with_price = [(idx, p) for idx, p in items if p != float('inf')]
            if items_with_price:
                best = min(items_with_price, key=lambda x: x[1])
                lines.append(f"- **{hood}**: {listings[best[0]].get('name', 'N/A')[:40]} (${best[1]:,})")
    
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Data Notes")
    lines.append("")
    lines.append("- **Hotels.com**: Prices extracted from search URLs (`top_dp` param). Some pages blocked automated access.")
    lines.append("- **Airbnb**: One listing (Port Barcelona) scraped successfully. Prices require manual check.")
    lines.append("- **VRBO**: $403 may be per-night or partial; verify on site.")
    lines.append("- All listings: Aug 18-23, 2026, 6 adults. Prices in USD.")
    lines.append("")
    lines.append("*Report generated from scraped listing data. Prices and availability may vary.*")
    
    return "\n".join(lines)


def main():
    listings = load_listings()
    if not listings:
        print("No listing data found. Run scraper.py first.")
        return
    
    report = generate_report(listings)
    
    with open("VACATION_LISTINGS_REPORT.md", "w") as f:
        f.write(report)
    
    print("Report saved to VACATION_LISTINGS_REPORT.md")
    print("\n--- Preview ---")
    print(report[:2000] + "..." if len(report) > 2000 else report)


if __name__ == "__main__":
    main()
