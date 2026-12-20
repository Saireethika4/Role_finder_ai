"""
Fetches publicly accessible web pages.

Strategy (in order):
  1. requests + trafilatura  (fast, no JS rendering)
  2. BeautifulSoup static HTML fallback
  3. Playwright headless Chrome (JS-heavy pages, optional dep)

Never logs in, never bypasses authentication.
Blocked URL patterns are skipped immediately.
Results are cached by URL to avoid redundant fetches.
"""
from __future__ import annotations

import logging
from typing import Optional

import requests
import trafilatura  # type: ignore

from utils.caching import get as cache_get, set as cache_set

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# Pages that require authentication — never attempt to fetch
_BLOCKED_PATTERNS: list[str] = [
    "linkedin.com",    # profile pages behind login wall
    "facebook.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "glassdoor.com",       # requires login for details
]

_MIN_TEXT_LENGTH = 80   # discard pages with fewer chars of extracted text


def _is_blocked(url: str) -> bool:
    from urllib.parse import urlsplit
    import ipaddress
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower().rstrip(".")
        if parts.scheme not in ("http", "https") or parts.username or not host or "." not in host:
            return True
        if parts.port not in (None, 80, 443):
            return True
        try:
            return not ipaddress.ip_address(host).is_global
        except ValueError:
            return host.endswith((".local", ".internal", ".localhost")) or any(
                host == p or host.endswith("." + p) for p in _BLOCKED_PATTERNS)
    except ValueError:
        return True


def fetch_page(url: str, timeout: int = 15, try_playwright: bool = False) -> Optional[str]:
    """
    Return clean extracted text from *url*, or None on failure.
    Results are cached so the same URL is never fetched twice per session.

    Args:
        url:            The URL to fetch.
        timeout:        HTTP request timeout in seconds.
        try_playwright: If True, falls back to Playwright for JS-heavy pages.
    """
    if not url or not url.startswith("http"):
        return None

    if _is_blocked(url):
        logger.debug("Blocked URL skipped: %s", url[:80])
        return None

    # ── Cache hit ──────────────────────────────────────────────────────────────
    cached = cache_get("pages", url)
    if cached is not None:
        logger.debug("Cache hit for URL: %s", url[:60])
        return cached

    from config.settings import OFFLINE
    if OFFLINE:
        return None
    text: Optional[str] = None

    # ── Attempt 1: requests + trafilatura ─────────────────────────────────────
    try:
        resp = requests.get(
            url, headers=_HEADERS, timeout=timeout,
            allow_redirects=False, stream=False,
        )
        resp.raise_for_status()
        if resp.status_code != 200:
            return None
        # Reject non-HTML responses early
        ct = resp.headers.get("Content-Type", "")
        if "html" not in ct and "text" not in ct:
            logger.debug("Non-HTML content-type (%s) at %s", ct, url[:60])
        else:
            extracted = trafilatura.extract(
                resp.text,
                include_links=True,
                include_tables=True,
                no_fallback=False,
            )
            if extracted and len(extracted) >= _MIN_TEXT_LENGTH:
                text = extracted
            if not text:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "html.parser")
                for node in soup.select("nav, footer, header, script, style, form"):
                    node.decompose()
                body = soup.get_text(" ", strip=True)
                if len(body) >= _MIN_TEXT_LENGTH:
                    text = body
    except Exception as exc:
        logger.debug("Public page unavailable: %s", type(exc).__name__)
        return None

    if not text and try_playwright:
        text = _fetch_playwright(url)

    if text:
        cache_set("pages", url, text)
        logger.debug("Fetched %d chars from %s", len(text), url[:60])
    else:
        logger.debug("Could not extract text from %s", url[:60])

    return text


def _fetch_playwright(url: str) -> Optional[str]:
    """Playwright fallback — only called when try_playwright=True."""
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page(service_workers="block")
                page.route("**/*", lambda route: route.abort() if _is_blocked(route.request.url)
                           or (route.request.is_navigation_request() and route.request.url != url)
                           else route.continue_())
                page.goto(url, timeout=25_000)
                page.wait_for_load_state("networkidle", timeout=15_000)
                html = page.content()
            finally:
                browser.close()
        extracted = trafilatura.extract(html, include_links=True, include_tables=True)
        if extracted and len(extracted) >= _MIN_TEXT_LENGTH:
            return extracted
    except Exception as exc:
        logger.debug("Playwright fetch failed (%s): %s", url[:60], exc)
    return None
