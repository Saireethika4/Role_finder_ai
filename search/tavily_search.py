"""
Tavily Search provider — uses the free monthly allowance.
"""
from __future__ import annotations

import logging
from config.settings import free_account
from typing import List

from config.settings import TAVILY_API_KEY

logger = logging.getLogger(__name__)


class TavilySearch:
    name = "tavily"

    def is_available(self) -> bool:
        if not free_account(self.name) or not TAVILY_API_KEY:
            return False
        try:
            from tavily import TavilyClient  # type: ignore
            return True
        except ImportError:
            logger.warning("tavily-python not installed.")
            return False

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        if not self.is_available():
            raise RuntimeError("Free account unavailable")
        from tavily import TavilyClient  # type: ignore
        client = TavilyClient(api_key=TAVILY_API_KEY)
        response = client.search(query=query, max_results=max_results, search_depth="basic", timeout=20)
        results = []
        for r in response.get("results", []):
            results.append({
                "url": r.get("url", ""),
                "title": r.get("title", ""),
                "snippet": r.get("content", ""),
                "source": "tavily",
            })
        return results
