from __future__ import annotations

import json
import re
from datetime import date
from typing import Any, Iterable
from urllib.parse import parse_qs, unquote_plus, urlparse

from dateutil.parser import isoparse


def parse_url_params(url: str) -> dict[str, Any]:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query, keep_blank_values=True)
    # Flatten singletons; keep lists otherwise.
    out: dict[str, Any] = {}
    for k, v in qs.items():
        if len(v) == 1:
            out[k] = v[0]
        else:
            out[k] = v
    return out


def parse_date_maybe(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return isoparse(value).date()
    except Exception:
        return None


def to_float_maybe(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except Exception:
        return None


def to_int_maybe(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(float(value))
    except Exception:
        return None


def clean_text(s: str | None) -> str | None:
    if not s:
        return None
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


def deep_get(obj: Any, path: Iterable[str | int]) -> Any:
    cur = obj
    for p in path:
        if isinstance(p, int):
            if not isinstance(cur, list) or p >= len(cur):
                return None
            cur = cur[p]
        else:
            if not isinstance(cur, dict) or p not in cur:
                return None
            cur = cur[p]
    return cur


def deep_find_keys(obj: Any, keys: set[str], max_hits: int = 50) -> list[tuple[list[str | int], Any]]:
    hits: list[tuple[list[str | int], Any]] = []

    def rec(node: Any, path: list[str | int]) -> None:
        nonlocal hits
        if len(hits) >= max_hits:
            return
        if isinstance(node, dict):
            for k, v in node.items():
                if k in keys:
                    hits.append((path + [k], v))
                    if len(hits) >= max_hits:
                        return
                rec(v, path + [k])
        elif isinstance(node, list):
            for i, v in enumerate(node):
                rec(v, path + [i])
                if len(hits) >= max_hits:
                    return

    rec(obj, [])
    return hits


def extract_json_ld(html: str) -> list[Any]:
    # Lightweight extraction without relying on a full DOM.
    out: list[Any] = []
    for m in re.finditer(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S | re.I):
        raw = m.group(1).strip()
        if not raw:
            continue
        try:
            out.append(json.loads(raw))
        except Exception:
            # Sometimes multiple JSON objects are concatenated; try a best-effort cleanup.
            try:
                raw2 = unquote_plus(raw)
                out.append(json.loads(raw2))
            except Exception:
                continue
    return out


def extract_meta_content(html: str, meta_property_or_name: str) -> str | None:
    # Match: <meta property="og:title" content="...">
    pat = re.compile(
        rf'<meta[^>]+(?:property|name)="{re.escape(meta_property_or_name)}"[^>]+content="(.*?)"[^>]*>',
        re.I | re.S,
    )
    m = pat.search(html)
    if not m:
        return None
    return clean_text(re.sub(r"&quot;", '"', m.group(1)))

