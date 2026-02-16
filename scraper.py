#!/usr/bin/env python3
"""
Vacation Listings Scraper
Scrapes Hotels.com, Airbnb, and VRBO listing pages and extracts comparison data.
"""

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Optional

from playwright.async_api import async_playwright, Page, TimeoutError as PlaywrightTimeout


@dataclass
class Listing:
    url: str
    source: str  # hotels, airbnb, vrbo
    name: str = ""
    price: Optional[str] = None
    total_price: Optional[str] = None
    location: str = ""
    neighborhood: str = ""
    rating: Optional[float] = None
    review_count: Optional[int] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    guests: Optional[int] = None
    amenities: list[str] = field(default_factory=list)
    description: str = ""
    raw_data: dict = field(default_factory=dict)


def extract_price_from_url(url: str) -> Optional[int]:
    """Extract top_dp (total price in USD) from URLs."""
    match = re.search(r'top_dp=(\d+)', url)
    return int(match.group(1)) if match else None


def extract_property_name_from_url(url: str) -> str:
    """Extract property name from Hotels.com URL path."""
    if "hotels.com" not in url:
        return ""
    # Match pattern: /ho123/property-name-slug/ or /ho123/
    match = re.search(r'hotels\.com/ho\d+/([^/?]+)', url)
    if match:
        name = match.group(1).replace("-", " ").title()
        # Remove trailing country/city suffixes
        for suffix in [" Barcelona Spain", " Spain", " Barcelona"]:
            if name.endswith(suffix):
                name = name[:-len(suffix)].strip()
        return name
    return ""


def extract_neighborhood_from_url(url: str) -> str:
    """Extract neighborhood from URL destination/region params."""
    if "Barceloneta" in url or "neighborhoodId=6046261" in url:
        return "Barceloneta Beach"
    if "El+Born" in url or "El Born" in url or "neighborhoodId=6046263" in url or "neighborhoodId=6003476" in url:
        return "El Born"
    if "Gothic" in url or "neighborhoodId=6046263" in url:
        return "Gothic Quarter"
    if "ramblas" in url.lower():
        return "Las Ramblas"
    return ""


async def scrape_hotels_com(page: Page, url: str) -> Listing:
    """Scrape a Hotels.com property page."""
    listing = Listing(url=url, source="Hotels.com")
    
    # Extract reliable data from URL params (before page load, in case it fails)
    if price := extract_price_from_url(url):
        listing.raw_data["url_price_usd"] = price
        listing.total_price = f"${price:,}"
    if name := extract_property_name_from_url(url):
        listing.name = name
    if hood := extract_neighborhood_from_url(url):
        listing.neighborhood = hood
    listing.location = "Barcelona, Spain"
    
    try:
        await page.goto(url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)  # Allow dynamic content to load
        
        # Property name
        try:
            name_el = await page.query_selector('h1[data-testid="property-name"], .uitk-heading-1, h1.uitk-heading')
            if name_el:
                listing.name = (await name_el.text_content() or "").strip()
        except Exception:
            pass
            
        # Price - Hotels.com often shows "total price"
        try:
            price_el = await page.query_selector('[data-testid="price-summary"], .uitk-type-500, [class*="price"]')
            if price_el:
                price_text = (await price_el.text_content() or "").strip()
                listing.price = price_text
                listing.total_price = price_text
        except Exception:
            pass
            
        # Supplement with scraped location if we got it
        if not listing.neighborhood and (hood := extract_neighborhood_from_url(url)):
            listing.neighborhood = hood
        if not listing.location:
            listing.location = "Barcelona, Spain"
        
        # Rating
        try:
            rating_el = await page.query_selector('[data-testid="review-score"], .uitk-badge, [aria-label*="rating"]')
            if rating_el:
                rating_text = (await rating_el.text_content() or "").strip()
                match = re.search(r'(\d+\.?\d*)', rating_text)
                if match:
                    listing.rating = float(match.group(1))
        except Exception:
            pass
            
        # Review count
        try:
            reviews_el = await page.query_selector('[data-testid="review-count"], [class*="review"]')
            if reviews_el:
                reviews_text = (await reviews_el.text_content() or "").strip()
                match = re.search(r'(\d+)', reviews_text.replace(",", ""))
                if match:
                    listing.review_count = int(match.group(1))
        except Exception:
            pass
            
        # Get page content for additional parsing
        content = await page.content()
        
            
        # Amenities
        try:
            amenity_els = await page.query_selector_all('[data-testid="amenity"], .uitk-icon, [class*="amenity"]')
            seen = set()
            for el in amenity_els[:20]:
                text = (await el.text_content() or "").strip()
                if text and len(text) < 50 and text not in seen:
                    seen.add(text)
                    listing.amenities.append(text)
        except Exception:
            pass
            
    except PlaywrightTimeout:
        listing.raw_data["error"] = "Page load timeout"
    except Exception as e:
        listing.raw_data["error"] = str(e)
        
    return listing


async def scrape_airbnb(page: Page, url: str) -> Listing:
    """Scrape an Airbnb listing page."""
    listing = Listing(url=url, source="Airbnb")
    
    try:
        await page.goto(url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(3)  # Airbnb loads content dynamically
        
        # Property name
        try:
            name_el = await page.query_selector('h1, [data-testid="listing-title"], ._fecoyn4')
            if name_el:
                listing.name = (await name_el.text_content() or "").strip()
        except Exception:
            pass
            
        # Price
        try:
            price_el = await page.query_selector('[data-testid="price-availability-row"], ._1y74zjx, [class*="Price"]')
            if price_el:
                listing.price = (await price_el.text_content() or "").strip()
        except Exception:
            pass
            
        # Location
        listing.location = "Barcelona, Spain"
        
        # Rating
        try:
            rating_el = await page.query_selector('[data-testid="reviews-link"], ._12ka83z5')
            if rating_el:
                rating_text = (await rating_el.text_content() or "").strip()
                match = re.search(r'(\d+\.?\d*)', rating_text)
                if match:
                    listing.rating = float(match.group(1))
                rev_match = re.search(r'\(([\d,]+)\s*reviews?\)', rating_text)
                if rev_match:
                    listing.review_count = int(rev_match.group(1).replace(",", ""))
        except Exception:
            pass
            
        # Room info (bedrooms, baths, guests)
        try:
            room_el = await page.query_selector('[data-testid="listing-property-type"], ._cv5qq4')
            if room_el:
                room_text = (await room_el.text_content() or "").strip()
                listing.raw_data["room_info"] = room_text
                if "bedroom" in room_text.lower():
                    bed_match = re.search(r'(\d+)\s*bedroom', room_text, re.I)
                    if bed_match:
                        listing.bedrooms = int(bed_match.group(1))
                if "bath" in room_text.lower():
                    bath_match = re.search(r'(\d+)\s*bath', room_text, re.I)
                    if bath_match:
                        listing.bathrooms = int(bath_match.group(1))
                if "guest" in room_text.lower():
                    guest_match = re.search(r'(\d+)\s*guest', room_text, re.I)
                    if guest_match:
                        listing.guests = int(guest_match.group(1))
        except Exception:
            pass
            
    except PlaywrightTimeout:
        listing.raw_data["error"] = "Page load timeout"
    except Exception as e:
        listing.raw_data["error"] = str(e)
        
    return listing


async def scrape_vrbo(page: Page, url: str) -> Listing:
    """Scrape a VRBO listing page."""
    listing = Listing(url=url, source="VRBO")
    
    # Extract from URL before page load
    if price := extract_price_from_url(url):
        listing.raw_data["url_price_usd"] = price
        listing.total_price = f"${price:,}"
    listing.location = "Barcelona, Spain"
    listing.neighborhood = "Gothic Quarter"
    
    try:
        await page.goto(url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)
        
        # Property name
        try:
            name_el = await page.query_selector('h1, [data-testid="listing-title"], .uitk-heading-1')
            if name_el:
                listing.name = (await name_el.text_content() or "").strip()
        except Exception:
            pass
            
        # Location
        listing.location = "Barcelona, Spain"
        listing.neighborhood = "Gothic Quarter"  # From URL destination
        
        # Rating
        try:
            rating_el = await page.query_selector('[data-testid="review-score"], [class*="rating"]')
            if rating_el:
                rating_text = (await rating_el.text_content() or "").strip()
                match = re.search(r'(\d+\.?\d*)', rating_text)
                if match:
                    listing.rating = float(match.group(1))
        except Exception:
            pass
            
    except PlaywrightTimeout:
        listing.raw_data["error"] = "Page load timeout"
    except Exception as e:
        listing.raw_data["error"] = str(e)
        
    return listing


def get_scraper_for_url(url: str):
    """Return the appropriate scraper function for the URL."""
    if "hotels.com" in url:
        return scrape_hotels_com
    elif "airbnb.com" in url:
        return scrape_airbnb
    elif "vrbo.com" in url:
        return scrape_vrbo
    raise ValueError(f"Unknown source for URL: {url}")


async def scrape_listing(page: Page, url: str) -> Listing:
    """Scrape a single listing based on its URL."""
    scraper = get_scraper_for_url(url)
    return await scraper(page, url)


async def scrape_all(urls: list[str]) -> list[Listing]:
    """Scrape all listings from the given URLs."""
    results = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        
        for i, url in enumerate(urls):
            print(f"Scraping {i+1}/{len(urls)}: {url[:60]}...")
            try:
                listing = await scrape_listing(page, url)
                results.append(listing)
            except Exception as e:
                results.append(Listing(url=url, source="Unknown", raw_data={"error": str(e)}))
            await asyncio.sleep(1)  # Be polite to servers
        
        await browser.close()
    
    return results


def main():
    """Main entry point - scrape the provided URLs and output JSON."""
    urls = [
        "https://www.hotels.com/ho404118/inspired-apartments-barcelona-spain?chkin=2026-08-18&chkout=2026-08-23&destination=Barceloneta+Beach&neighborhoodId=6046261&top_dp=2938&top_cur=USD",
        "https://www.hotels.com/ho302524/las-ramblas-pasaje-bacardi-apartments-barcelona-spain?chkin=2026-08-18&chkout=2026-08-23&destination=Barceloneta&neighborhoodId=6046261&top_dp=2435&top_cur=USD",
        "https://www.hotels.com/ho3808717312/mh-apartments-ramblas/?chkin=2026-08-18&chkout=2026-08-23&destination=El+Born&neighborhoodId=6046263&top_dp=2066&top_cur=USD",
        "https://www.hotels.com/ho719936832/?chkin=2026-08-18&chkout=2026-08-23&destination=El+Born&neighborhoodId=6003476&top_dp=3196&top_cur=USD",
        "https://www.airbnb.com/rooms/644063574240339817?adults=6&check_in=2026-08-18&check_out=2026-08-23",
        "https://www.airbnb.com/rooms/1002233?adults=6&check_in=2026-08-18&check_out=2026-08-23",
        "https://www.vrbo.com/pdp/lo/23087811?chkin=2026-08-18&chkout=2026-08-23&destination=Gothic+Quarter&adults=6&top_dp=403&top_cur=USD",
    ]
    
    results = asyncio.run(scrape_all(urls))
    
    # Serialize for JSON
    output = []
    for r in results:
        output.append({
            "url": r.url,
            "source": r.source,
            "name": r.name,
            "price": r.price,
            "total_price": r.total_price,
            "location": r.location,
            "neighborhood": r.neighborhood,
            "rating": r.rating,
            "review_count": r.review_count,
            "bedrooms": r.bedrooms,
            "bathrooms": r.bathrooms,
            "guests": r.guests,
            "amenities": r.amenities,
            "raw_data": r.raw_data,
        })
    
    with open("listings_data.json", "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"\nScraped {len(results)} listings. Data saved to listings_data.json")
    return results


if __name__ == "__main__":
    main()
