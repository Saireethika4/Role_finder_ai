"""
Unit tests for AIProviderManager — provider switching and quota handling.
"""
import pytest
from unittest.mock import MagicMock, patch


def _make_ai_provider(name, available, response=None, raises=None):
    p = MagicMock()
    p.name = name
    p.model_name = f"{name}-test-model"
    p.is_available.return_value = available
    if raises:
        p.complete.side_effect = raises
    else:
        p.complete.return_value = response or "mock response"
    return p


class TestAIProviderManager:
    def _build_manager(self, providers):
        from providers.ai_provider_manager import AIProviderManager
        mgr = AIProviderManager.__new__(AIProviderManager)
        mgr._providers = providers
        mgr._active_index = 0
        mgr._active_provider = None
        return mgr

    def test_uses_first_available(self):
        p1 = _make_ai_provider("gemini", False)
        p2 = _make_ai_provider("groq", True, response="Hello from Groq")
        mgr = self._build_manager([p1, p2])

        result, name = mgr.complete("test prompt")
        assert name == "groq"
        assert result == "Hello from Groq"

    def test_fallback_on_quota_error(self):
        p1 = _make_ai_provider("gemini", True, raises=Exception("429 quota exceeded"))
        p2 = _make_ai_provider("groq", True, response="fallback")
        mgr = self._build_manager([p1, p2])

        result, name = mgr.complete("test", max_fallbacks=4)
        assert name == "groq"

    def test_raises_when_all_exhausted(self):
        p1 = _make_ai_provider("gemini", False)
        p2 = _make_ai_provider("groq", False)
        mgr = self._build_manager([p1, p2])

        with pytest.raises(RuntimeError):
            mgr.complete("test")

    def test_records_active_provider(self):
        p1 = _make_ai_provider("gemini", True, response="OK")
        mgr = self._build_manager([p1])

        mgr.complete("test")
        assert mgr.active_provider_name == "gemini"

    def test_provider_status_list(self):
        p1 = _make_ai_provider("gemini", True)
        p2 = _make_ai_provider("ollama", False)
        mgr = self._build_manager([p1, p2])

        status = mgr.provider_status()
        assert len(status) == 2
        gemini_status = next(s for s in status if s["name"] == "gemini")
        assert gemini_status["available"] is True
