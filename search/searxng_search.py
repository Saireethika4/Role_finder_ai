"""
SearXNG self-hosted search fallback.
Requires a local or self-hosted SearXNG instance accessible at SEARXNG_BASE_URL.
"""
from __future__ import annotations

import logging
import requests
from config.settings import SEARXNG_BASE_URL

logger = logging.getLogger(__name__)


class SearXNGSearch:
    name = "searxng"

    def is_available(self) -> bool:
        from config.settings import OFFLINE
        if OFFLINE:
            return False
        try:
            resp = requests.get(f"{SEARXNG_BASE_URL}/", timeout=2, allow_redirects=False)
            return resp.status_code in (200, 302)
        except (requests.ConnectionError, requests.Timeout):
            return False

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        params = {
            "q": query,
            "format": "json",
            "engines": "google cse,duckduckgo,brave,yahoo,bing,google",
            "safesearch": 2,
            "language": "en",
        }
        resp = requests.get(
            f"{SEARXNG_BASE_URL}/search",
            params=params,
            timeout=15, allow_redirects=False,
            headers={"Accept": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
        self.partial = bool(data.get("unresponsive_engines"))
        if not data.get("results") and self.partial:
            raise RuntimeError("SearXNG engine failure")
        results = []
        for r in data.get("results", [])[:max_results]:
            results.append({
                "url": r.get("url", ""),
                "title": r.get("title", ""),
                "snippet": r.get("content", ""),
                "source": "searxng",
            })
        return results
