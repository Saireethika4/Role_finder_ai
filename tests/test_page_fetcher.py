"""
Tests for page_fetcher — all network calls are mocked.
"""
import pytest
from unittest.mock import patch, MagicMock


class TestFetchPage:
    def test_blocked_url_returns_none(self):
        from extraction.page_fetcher import fetch_page
        result = fetch_page("https://www.linkedin.com/in/someuser")
        assert result is None

    def test_blocked_facebook_returns_none(self):
        from extraction.page_fetcher import fetch_page
        result = fetch_page("https://www.facebook.com/profile/123")
        assert result is None

    def test_cache_hit_skips_network(self):
        from extraction.page_fetcher import fetch_page
        with patch("extraction.page_fetcher.cache_get", return_value="cached text"), \
             patch("extraction.page_fetcher.requests.get") as mock_get:
            result = fetch_page("https://example.com/page")
        mock_get.assert_not_called()
        assert result == "cached text"

    def test_successful_fetch_cached(self):
        import requests as req
        from extraction.page_fetcher import fetch_page

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {"Content-Type": "text/html"}
        mock_resp.text = "<html><body><p>" + "A" * 200 + "</p></body></html>"
        mock_resp.raise_for_status = MagicMock()

        with patch("extraction.page_fetcher.cache_get", return_value=None), \
             patch("extraction.page_fetcher.cache_set") as mock_cache_set, \
             patch("extraction.page_fetcher.requests.get", return_value=mock_resp), \
             patch("extraction.page_fetcher.trafilatura.extract",
                   return_value="Extracted text " * 10):
            result = fetch_page("https://example.com/team")

        assert result is not None
        assert len(result) > 0
        mock_cache_set.assert_called_once()

    def test_http_error_returns_none(self):
        import requests as req
        from extraction.page_fetcher import fetch_page

        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = req.exceptions.HTTPError("404")
        mock_resp.headers = {"Content-Type": "text/html"}

        with patch("extraction.page_fetcher.cache_get", return_value=None), \
             patch("extraction.page_fetcher.requests.get", return_value=mock_resp), \
             patch("extraction.page_fetcher.trafilatura.fetch_url", return_value=None):
            result = fetch_page("https://example.com/notfound")

        assert result is None

    def test_non_http_url_returns_none(self):
        from extraction.page_fetcher import fetch_page
        assert fetch_page("") is None
        assert fetch_page("ftp://example.com") is None

    def test_is_blocked_patterns(self):
        from extraction.page_fetcher import _is_blocked
        assert _is_blocked("https://linkedin.com/in/user") is True
        assert _is_blocked("https://www.facebook.com") is True
        assert _is_blocked("https://twitter.com/user") is True
        assert _is_blocked("https://infosys.com/leadership") is False
        assert _is_blocked("https://zoho.com/about") is False
