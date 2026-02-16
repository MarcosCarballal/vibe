from __future__ import annotations

import time
from dataclasses import dataclass

import requests


DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}


@dataclass(frozen=True)
class FetchResult:
    url: str
    status_code: int | None
    blocked: bool
    error: str | None
    text: str | None
    fetched_via: str


def fetch_html(url: str, timeout_s: int = 30, max_retries: int = 2) -> FetchResult:
    last_err: str | None = None
    for attempt in range(max_retries + 1):
        try:
            r = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout_s)
            blocked = r.status_code in (403, 429) or "Bot or Not?" in (r.text[:5000] if r.text else "")
            return FetchResult(
                url=url,
                status_code=r.status_code,
                blocked=blocked,
                error=None,
                text=r.text,
                fetched_via="requests",
            )
        except Exception as e:  # noqa: BLE001
            last_err = str(e)
            if attempt < max_retries:
                time.sleep(1.5 * (2**attempt))
            continue
    return FetchResult(url=url, status_code=None, blocked=False, error=last_err, text=None, fetched_via="requests")


def fetch_html_playwright(url: str, timeout_s: int = 45) -> FetchResult:
    # Optional; used only if the user passes --use-browser.
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception as e:  # noqa: BLE001
        return FetchResult(url=url, status_code=None, blocked=False, error=f"playwright import failed: {e}", text=None, fetched_via="playwright")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(user_agent=DEFAULT_HEADERS["User-Agent"], locale="en-US")
            page = ctx.new_page()
            resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout_s * 1000)
            # Best-effort extra wait for hydration.
            page.wait_for_timeout(1500)
            html = page.content()
            status = resp.status if resp else None
            blocked = (status in (403, 429)) or ("Bot or Not?" in html[:5000])
            ctx.close()
            browser.close()
            return FetchResult(url=url, status_code=status, blocked=blocked, error=None, text=html, fetched_via="playwright")
    except Exception as e:  # noqa: BLE001
        return FetchResult(url=url, status_code=None, blocked=False, error=str(e), text=None, fetched_via="playwright")

