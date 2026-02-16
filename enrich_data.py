#!/usr/bin/env python3
"""Enrich scraped data with URL-derived property names and neighborhoods."""

import json
import re


def extract_property_name_from_url(url: str) -> str:
    if "hotels.com" not in url:
        return ""
    match = re.search(r'hotels.com/ho\d+/([^/?]+)', url)
    if match:
        name = match.group(1).replace("-", " ").title()
        if name == "Mh Apartments Ramblas":
            name = "MH Apartments Ramblas"
        for suffix in [" Barcelona Spain", " Spain", " Barcelona"]:
            if name.endswith(suffix):
                name = name[:-len(suffix)].strip()
        return name
    return ""


def extract_price_from_url(url: str):
    match = re.search(r'top_dp=(\d+)', url)
    return int(match.group(1)) if match else None


def extract_neighborhood_from_url(url: str) -> str:
    if "Barceloneta" in url or "neighborhoodId=6046261" in url:
        return "Barceloneta Beach"
    if "El+Born" in url or "El Born" in url or "neighborhoodId=6046263" in url or "neighborhoodId=6003476" in url:
        return "El Born"
    if "Gothic" in url:
        return "Gothic Quarter"
    if "ramblas" in url.lower():
        return "Las Ramblas"
    return ""


# Neighborhood from user's original search (destination param in URLs)
# Index-based: URL path "ramblas" can mean property name, not search area
NEIGHBORHOOD_BY_INDEX = {
    0: "Barceloneta Beach",   # Inspired Apartments - destination was Barceloneta Beach
    1: "Barceloneta Beach",   # Las Ramblas Pasaje Bacardi - destination was Barceloneta
    2: "El Born",             # MH Apartments Ramblas - destination was El Born
    3: "El Born",             # Hotels.com ho719936832 - destination was El Born
    4: "Barcelona",           # Port Barcelona Airbnb
    5: "Barcelona",           # Airbnb room 1002233
    6: "Gothic Quarter",      # VRBO
}


def main():
    try:
        with open("listings_data.json") as f:
            data = json.load(f)
    except FileNotFoundError:
        print("Run scraper.py first")
        return

    for i, listing in enumerate(data):
        url = listing.get("url", "")
        # Fill in name from URL if missing
        if not listing.get("name"):
            name = extract_property_name_from_url(url)
            if name:
                listing["name"] = name
            elif "hotels.com" in url and i == 3:  # 4th Hotels.com has no name in path
                listing["name"] = "Barcelona Apartment (El Born)"
            elif "vrbo.com" in url:
                listing["name"] = "VRBO Gothic Quarter Property"
            elif "airbnb.com" in url and i == 5:
                listing["name"] = "Airbnb Listing (room 1002233)"
        # Fill in neighborhood - prefer index mapping (from user's search context)
        hood = NEIGHBORHOOD_BY_INDEX.get(i) or extract_neighborhood_from_url(url)
        listing["neighborhood"] = hood if hood else (listing.get("neighborhood") or "-")
        # Fill in location if missing
        if not listing.get("location"):
            listing["location"] = "Barcelona, Spain"
        # Fill in price from URL if missing (for timeouts)
        if "url_price_usd" not in listing.get("raw_data", {}):
            price = extract_price_from_url(url)
            if price:
                listing.setdefault("raw_data", {})["url_price_usd"] = price
                listing["total_price"] = f"${price:,}"
        # Fix capitalization
        if listing.get("name") == "Mh Apartments Ramblas":
            listing["name"] = "MH Apartments Ramblas"

    with open("listings_data.json", "w") as f:
        json.dump(data, f, indent=2)
    print("Enriched listings_data.json")


if __name__ == "__main__":
    main()
