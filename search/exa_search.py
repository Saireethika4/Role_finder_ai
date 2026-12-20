"""
Exa Search provider — uses the free monthly allowance.
"""
from __future__ import annotations

import logging
from config.settings import free_account
from config.settings import EXA_API_KEY

logger = logging.getLogger(__name__)


class ExaSearch:
    name = "exa"

    def is_available(self) -> bool:
        if not free_account(self.name) or not EXA_API_KEY:
            return False
        try:
            from exa_py import Exa  # type: ignore
            return True
        except ImportError:
            logger.warning("exa-py not installed.")
            return False

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        if not self.is_available():
            raise RuntimeError("Free account unavailable")
        from exa_py import Exa  # type: ignore
        client = Exa(api_key=EXA_API_KEY)
        response = client.search(
            query,
            num_results=max_results,
            contents={"text": {"max_characters": 500}},
        )
        results = []
        for r in response.results:
            results.append({
                "url": r.url,
                "title": getattr(r, "title", ""),
                "snippet": getattr(r, "text", "") or "",
                "source": "exa",
            })
        return results
