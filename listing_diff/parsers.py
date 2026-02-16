from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

from .fetch import fetch_html, fetch_html_playwright
from .models import FetchInfo, Listing, Price
from .utils import (
    clean_text,
    deep_find_keys,
    extract_json_ld,
    extract_meta_content,
    parse_date_maybe,
    parse_url_params,
    to_float_maybe,
    to_int_maybe,
)


def detect_source(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "airbnb." in host:
        return "airbnb"
    if "hotels.com" in host:
        return "hotels.com"
    if "vrbo.com" in host:
        return "vrbo"
    return "unknown"


def parse_common_from_url(listing: Listing) -> None:
    params = parse_url_params(listing.url)
    listing.url_params = params

    # Guests
    listing.guests = to_int_maybe(params.get("adults") or params.get("rm1") or params.get("guests"))

    # Dates (varies by site)
    listing.check_in = parse_date_maybe(params.get("check_in") or params.get("chkin") or params.get("d1") or params.get("startDate"))
    listing.check_out = parse_date_maybe(params.get("check_out") or params.get("chkout") or params.get("d2") or params.get("endDate"))

    # Location hints
    listing.destination = clean_text(params.get("destination"))
    latlong = params.get("latLong")
    if isinstance(latlong, str) and "," in latlong:
        lat_s, lng_s = latlong.split(",", 1)
        listing.lat = to_float_maybe(lat_s)
        listing.lng = to_float_maybe(lng_s)

    # Expedia group property id
    pid = params.get("expediaPropertyId")
    if pid:
        listing.property_id = str(pid)

    # URL-provided price hints (often present in Hotels/Vrbo URLs)
    top_dp = params.get("top_dp")
    top_cur = params.get("top_cur")
    if top_dp:
        listing.price.raw["top_dp"] = top_dp
    if top_cur:
        listing.price.currency = str(top_cur)


def parse_expedia_group(listing: Listing, use_browser: bool) -> Listing:
    # Try to fetch; if blocked, fall back to URL-only fields.
    fetch_res = fetch_html_playwright(listing.url) if use_browser else fetch_html(listing.url)
    listing.fetch = FetchInfo(
        url=listing.url,
        status_code=fetch_res.status_code,
        blocked=fetch_res.blocked,
        error=fetch_res.error,
        fetched_via=fetch_res.fetched_via if fetch_res.text else "none",
    )
    if fetch_res.blocked:
        listing.notes.append("Fetch blocked (HTTP 403/429 Bot protection). Used URL parameters only.")
        # Best-effort: infer name from URL path slug
        slug = urlparse(listing.url).path.strip("/").split("/")[-1]
        if slug and slug not in ("", "pdp", "lo"):
            listing.name = clean_text(slug.replace("-", " "))
        return listing

    html = fetch_res.text or ""
    # Try JSON-LD for name / address / geo / rating (if present)
    for obj in extract_json_ld(html):
        if isinstance(obj, dict) and obj.get("@type") in ("Hotel", "LodgingBusiness"):
            listing.name = listing.name or clean_text(obj.get("name"))
            addr = obj.get("address")
            if isinstance(addr, dict):
                listing.address = listing.address or clean_text(
                    ", ".join([x for x in [addr.get("streetAddress"), addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")] if x])
                )
            geo = obj.get("geo")
            if isinstance(geo, dict):
                listing.lat = listing.lat or to_float_maybe(geo.get("latitude"))
                listing.lng = listing.lng or to_float_maybe(geo.get("longitude"))
            agg = obj.get("aggregateRating")
            if isinstance(agg, dict):
                listing.rating = listing.rating or to_float_maybe(agg.get("ratingValue"))
                listing.review_count = listing.review_count or to_int_maybe(agg.get("reviewCount"))
    listing.name = listing.name or extract_meta_content(html, "og:title")
    return listing


def _parse_airbnb_embedded_state(html: str) -> dict[str, Any] | None:
    # Airbnb often embeds a large JSON blob in a script tag with id="data-deferred-state".
    m = re.search(r'<script[^>]+id="data-deferred-state"[^>]*>(.*?)</script>', html, re.S | re.I)
    if not m:
        m = re.search(r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S | re.I)
    if not m:
        return None
    raw = m.group(1).strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def parse_airbnb(listing: Listing, use_browser: bool) -> Listing:
    fetch_res = fetch_html_playwright(listing.url) if use_browser else fetch_html(listing.url)
    listing.fetch = FetchInfo(
        url=listing.url,
        status_code=fetch_res.status_code,
        blocked=fetch_res.blocked,
        error=fetch_res.error,
        fetched_via=fetch_res.fetched_via if fetch_res.text else "none",
    )
    html = fetch_res.text or ""

    # JSON-LD tends to reliably contain title, rating, and some location info.
    jsonld = extract_json_ld(html)
    for obj in jsonld:
        if isinstance(obj, dict) and obj.get("@type") in ("Product", "LodgingBusiness", "Apartment", "House", "Hotel"):
            listing.name = listing.name or clean_text(obj.get("name"))
            agg = obj.get("aggregateRating")
            if isinstance(agg, dict):
                listing.rating = listing.rating or to_float_maybe(agg.get("ratingValue"))
                listing.review_count = listing.review_count or to_int_maybe(agg.get("reviewCount"))
            offers = obj.get("offers")
            if isinstance(offers, dict):
                listing.price.currency = listing.price.currency or clean_text(offers.get("priceCurrency"))
                listing.price.total = listing.price.total or to_float_maybe(offers.get("price"))
            elif isinstance(offers, list) and offers:
                o0 = offers[0]
                if isinstance(o0, dict):
                    listing.price.currency = listing.price.currency or clean_text(o0.get("priceCurrency"))
                    listing.price.total = listing.price.total or to_float_maybe(o0.get("price"))
            addr = obj.get("address")
            if isinstance(addr, dict):
                listing.address = listing.address or clean_text(
                    ", ".join([x for x in [addr.get("streetAddress"), addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")] if x])
                )
            geo = obj.get("geo")
            if isinstance(geo, dict):
                listing.lat = listing.lat or to_float_maybe(geo.get("latitude"))
                listing.lng = listing.lng or to_float_maybe(geo.get("longitude"))

    listing.name = listing.name or extract_meta_content(html, "og:title")

    # Deep-scan embedded state for capacity / room counts / price totals.
    state = _parse_airbnb_embedded_state(html)
    if state:
        hits = deep_find_keys(
            state,
            {
                "bedrooms",
                "beds",
                "bathrooms",
                "bathroomCount",
                "lat",
                "lng",
                "localizedCity",
                "city",
                "neighborhood",
                "listingTitle",
                "title",
                "reviewCount",
                "reviewsCount",
                "starRating",
                "avgRating",
                "rating",
                "price",
                "priceTotal",
                "totalPrice",
                "priceCurrency",
                "roomType",
                "propertyType",
                "amenities",
            },
            max_hits=200,
        )
        # Prefer the first numeric hits we find; store some raw for debugging.
        for path, val in hits:
            key = path[-1] if path else None
            if key in ("bedrooms",):
                listing.bedrooms = listing.bedrooms or to_float_maybe(val)
            elif key in ("beds",):
                listing.beds = listing.beds or to_float_maybe(val)
            elif key in ("bathrooms", "bathroomCount"):
                listing.bathrooms = listing.bathrooms or to_float_maybe(val)
            elif key == "lat":
                listing.lat = listing.lat or to_float_maybe(val)
            elif key == "lng":
                listing.lng = listing.lng or to_float_maybe(val)
            elif key in ("listingTitle", "title"):
                if isinstance(val, str):
                    listing.name = listing.name or clean_text(val)
            elif key in ("propertyType", "roomType"):
                if isinstance(val, str):
                    listing.property_type = listing.property_type or clean_text(val)
            elif key in ("avgRating", "starRating", "rating"):
                listing.rating = listing.rating or to_float_maybe(val)
            elif key in ("reviewCount", "reviewsCount"):
                listing.review_count = listing.review_count or to_int_maybe(val)
            elif key in ("priceCurrency",):
                if isinstance(val, str):
                    listing.price.currency = listing.price.currency or clean_text(val)
            elif key in ("priceTotal", "totalPrice"):
                listing.price.total = listing.price.total or to_float_maybe(val)
            elif key == "price":
                # Could be nested dict. Keep as raw if it looks useful.
                if isinstance(val, dict):
                    listing.price.raw.setdefault("price_objects", []).append({"path": path, "value": val})
        # Amenities are often big; try a dedicated scan for strings.
        amen_hits = deep_find_keys(state, {"title", "name"}, max_hits=500)
        amen_strings: list[str] = []
        for _, v in amen_hits:
            if isinstance(v, str) and 3 <= len(v) <= 40:
                amen_strings.append(clean_text(v) or "")
        # Keep only a small distinct sample to avoid noise.
        uniq = []
        seen = set()
        for s in amen_strings:
            if not s or s.lower() in seen:
                continue
            seen.add(s.lower())
            uniq.append(s)
            if len(uniq) >= 25:
                break
        if uniq:
            listing.amenities = listing.amenities or uniq

    if listing.fetch.status_code and listing.fetch.status_code >= 400 and not listing.fetch.blocked:
        listing.notes.append(f"Fetch returned HTTP {listing.fetch.status_code}. Parsed best-effort from response.")

    return listing


def parse_listing(url: str, use_browser: bool = False) -> Listing:
    source = detect_source(url)
    listing = Listing(url=url, source=source, fetch=FetchInfo(url=url))
    parse_common_from_url(listing)

    if source == "airbnb":
        return parse_airbnb(listing, use_browser=use_browser)
    if source in ("hotels.com", "vrbo"):
        return parse_expedia_group(listing, use_browser=use_browser)
    listing.fetch = FetchInfo(url=url, status_code=None, blocked=False, error=None, fetched_via="none")
    listing.notes.append("Unknown source; parsed URL parameters only.")
    return listing

