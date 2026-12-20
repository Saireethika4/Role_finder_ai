"""
Search Manager.

Selects the first available search provider, executes queries,
normalises and deduplicates results, and caches responses.
Tracks per-provider usage and switches when quota is exceeded.
"""
from __future__ import annotations

import logging
from utils.rate_limiter import RateLimiter
import time
switches = []

from config.settings import SEARCH_PROVIDER_PRIORITY
from search.tavily_search import TavilySearch
from search.exa_search import ExaSearch
from search.searxng_search import SearXNGSearch
from utils.caching import get as cache_get, set as cache_set

logger = logging.getLogger(__name__)

QUOTA_KEYWORDS = ("429", "credit", "quota", "limit exceeded", "402", "403", "insufficient")

_REGISTRY = {
    "tavily": TavilySearch,
    "exa": ExaSearch,
    "searxng": SearXNGSearch,
}

_usage: dict[str, dict] = {}


def _record(name: str, success: bool, rate_limited: bool = False) -> None:
    if name not in _usage:
        _usage[name] = {"requests": 0, "successes": 0, "failures": 0, "quota_errors": 0}
    _usage[name]["requests"] += 1
    if success:
        _usage[name]["successes"] += 1
    else:
        _usage[name]["failures"] += 1
    if rate_limited:
        _usage[name]["quota_errors"] += 1


def _is_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(kw in msg for kw in QUOTA_KEYWORDS)


def _normalise(results: list[dict]) -> list[dict]:
    seen_urls: set[str] = set()
    out = []
    for r in results:
        url = (r.get("url") or "").strip()
        if url and url not in seen_urls:
            seen_urls.add(url)
            out.append({
                "url": url,
                "title": (r.get("title") or "").strip(),
                "snippet": (r.get("snippet") or "").strip(),
                "source": r.get("source", "unknown"),
            })
    return out


class SearchManager:
    def __init__(self) -> None:
        self._providers: list = []
        self._active_name: str = "none"
        self.events = []
        self._limiter = RateLimiter(30)
        self._build()

    def _build(self) -> None:
        for name in SEARCH_PROVIDER_PRIORITY:
            cls = _REGISTRY.get(name)
            if cls:
                self._providers.append(cls())

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        # Check cache first
        self.failed = False
        previous = None
        scope = getattr(self, "scope", None)
        cache_key = "ranked-v2:" + query if scope else query
        self.unrelated = False
        cached = cache_get("search", cache_key)
        if cached is not None:
            logger.debug("Search cache hit: %s", query[:60])
            self._active_name = "cache"
            return cached[:max_results]

        self.failed = True
        for provider in self._providers:
            if not provider.is_available():
                continue
            try:
                if hasattr(self, "_limiter"):
                    self._limiter.wait()
                limit = 50 if scope and provider.name == "searxng" else max_results
                self._active_name = provider.name
                raw = provider.search(query, max_results=limit)
                results = _normalise(raw)
                if scope and results:
                    results = rank_hits(results, *scope)[:max_results]
                    if not results:
                        self.unrelated = True
                if results or not raw:
                    self.failed = False
                if hasattr(self, "events"):
                    self.events.append(("search", provider.name, "", True, False))
                if previous:
                    switches.append({"from":previous, "to":provider.name, "reason":"search fallback", "ts":time.time()})
                _record(provider.name, success=True)
                self._active_name = provider.name
                if not results:
                    previous = provider.name
                    continue
                cache_set("search", cache_key, results)
                logger.info("Search via %s: %d results for '%s'", provider.name, len(results), query[:60])
                return results
            except Exception as exc:
                rate_limited = _is_quota_error(exc)
                previous = provider.name
                if hasattr(self, "events"):
                    self.events.append(("search", provider.name, "", False, rate_limited))
                _record(provider.name, success=False, rate_limited=rate_limited)
                logger.warning("%s search failed: %s", provider.name, type(exc).__name__)
                continue

        if scope and not getattr(self, "used_related_cache", False):
            from utils.caching import recent_search_hits
            from verification.evidence import profile
            self.used_related_cache = True
            related = [hit for hit in rank_hits(_normalise(recent_search_hits()), *scope)
                       if profile(hit["url"]) and scope[1].search(hit["title"] + " " + hit["snippet"])]
            if related:
                self._active_name = "related cache"
                self.failed = False
                return related[:max_results]
        if self.failed:
            logger.error("All search providers unavailable")
        else:
            if not scope:
                cache_set("search", cache_key, [])
        return []

    @property
    def active_provider(self) -> str:
        return self._active_name

    def usage_stats(self) -> dict:
        return dict(_usage)

    def provider_status(self) -> list[dict]:
        return [
            {"name": p.name, "available": p.is_available()}
            for p in self._providers
        ]


def rank_hits(results, employer, titles):
    """Prefer matching profiles over generic homepages and unrelated pages."""
    from verification.evidence import profile
    ranked = []
    for hit in results:
        text = hit["title"] + " " + hit["snippet"]
        if not employer.search(text):
            continue
        role = titles.search(text)
        team = any(word in text.casefold() for word in ("leadership", "our team", "management team"))
        if not role and not team:
            continue
        score = 4 * bool(role) + 2 * bool(profile(hit["url"])) + bool(titles.search(hit["title"]))
        ranked.append((score, hit))
    return [hit for _, hit in sorted(ranked, key=lambda pair: -pair[0])]
