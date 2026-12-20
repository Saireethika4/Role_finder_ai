"""
Unit tests for SearchManager — provider selection and fallback.
Uses mock providers to avoid real network calls.
"""
import pytest
from unittest.mock import MagicMock, patch


def _make_mock_provider(name: str, available: bool, results=None, raises=None):
    p = MagicMock()
    p.name = name
    p.is_available.return_value = available
    if raises:
        p.search.side_effect = raises
    else:
        p.search.return_value = results or []
    return p


class TestSearchManager:
    def _build_manager(self, providers):
        from search.search_manager import SearchManager
        mgr = SearchManager.__new__(SearchManager)
        mgr._providers = providers
        mgr._active_name = "none"
        return mgr

    def test_uses_first_available(self):
        from search.search_manager import SearchManager
        p1 = _make_mock_provider("tavily", False)
        p2 = _make_mock_provider("exa", True, results=[{"url": "http://x.com", "title": "T", "snippet": "S", "source": "exa"}])
        mgr = self._build_manager([p1, p2])

        # Bypass cache for testing
        with patch("search.search_manager.cache_get", return_value=None), \
             patch("search.search_manager.cache_set"):
            results = mgr.search("test query")

        assert mgr._active_name == "exa"
        assert len(results) == 1

    def test_fallback_on_error(self):
        from search.search_manager import SearchManager
        p1 = _make_mock_provider("tavily", True, raises=Exception("quota exceeded"))
        p2 = _make_mock_provider("exa", True, results=[{"url": "http://y.com", "title": "Y", "snippet": "S2", "source": "exa"}])
        mgr = self._build_manager([p1, p2])

        with patch("search.search_manager.cache_get", return_value=None), \
             patch("search.search_manager.cache_set"):
            results = mgr.search("test")

        assert mgr._active_name == "exa"

    def test_all_unavailable_returns_empty(self):
        from search.search_manager import SearchManager
        p1 = _make_mock_provider("tavily", False)
        p2 = _make_mock_provider("exa", False)
        mgr = self._build_manager([p1, p2])

        with patch("search.search_manager.cache_get", return_value=None), \
             patch("search.search_manager.cache_set"):
            results = mgr.search("test")

        assert results == []

    def test_cache_hit_skips_provider(self):
        from search.search_manager import SearchManager
        p1 = _make_mock_provider("tavily", True)
        mgr = self._build_manager([p1])
        cached = [{"url": "http://cached.com", "title": "C", "snippet": "CS", "source": "tavily"}]

        with patch("search.search_manager.cache_get", return_value=cached):
            results = mgr.search("test")

        p1.search.assert_not_called()
        assert results == cached

    def test_deduplication(self):
        from search.search_manager import _normalise
        raw = [
            {"url": "http://dup.com", "title": "A", "snippet": "S1", "source": "tavily"},
            {"url": "http://dup.com", "title": "B", "snippet": "S2", "source": "exa"},
            {"url": "http://unique.com", "title": "C", "snippet": "S3", "source": "exa"},
        ]
        result = _normalise(raw)
        assert len(result) == 2
