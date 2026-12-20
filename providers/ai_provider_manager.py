"""
AI Provider Manager.

Selects the first available provider from the configured priority list.
Handles HTTP 429 / quota errors with exponential backoff and automatic
fallback to the next provider. Never silently falls back to a paid model.
"""
from __future__ import annotations

import logging
import time
from typing import Optional

from config.settings import AI_PROVIDER_PRIORITY, ZERO_COST_MODE
from providers.gemini_provider import GeminiProvider
from providers.groq_provider import GroqProvider
from providers.openrouter_provider import OpenRouterProvider
from providers.ollama_provider import OllamaProvider
from utils.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

# History of provider switches recorded during this session
_switch_history: list[dict] = []

_PROVIDER_REGISTRY: dict[str, type] = {
    "gemini": GeminiProvider,
    "groq": GroqProvider,
    "openrouter": OpenRouterProvider,
    "ollama": OllamaProvider,
}

QUOTA_ERRORS = (429,)
QUOTA_MESSAGES = ("429", "quota", "rate limit", "rate_limit", "resource_exhausted", "insufficient_quota")


def _is_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(kw in msg for kw in QUOTA_MESSAGES)


class AIProviderManager:
    """
    Instantiate once and call :meth:`complete` for every LLM request.
    Provider switching is handled internally.
    """

    def __init__(self) -> None:
        self._providers: list = []
        self._active_index: int = 0
        self._active_provider = None
        self._rate_limiter = RateLimiter(calls_per_minute=20)
        self.events = []
        self._build_providers()

    # ── Build ──────────────────────────────────────────────────────────────────

    def _build_providers(self) -> None:
        for name in AI_PROVIDER_PRIORITY:
            cls = _PROVIDER_REGISTRY.get(name)
            if cls:
                self._providers.append(cls())
            else:
                logger.warning("Unknown AI provider '%s' in priority list.", name)

    # ── Selection ──────────────────────────────────────────────────────────────

    def _get_available_provider(self, start_index: int = 0):
        for i in range(start_index, len(self._providers)):
            p = self._providers[i]
            if p.is_available():
                return p, i
        return None, -1

    # ── Public interface ───────────────────────────────────────────────────────

    def complete(self, prompt: str, system: str = "", max_fallbacks: int = 4) -> tuple[str, str]:
        """
        Return (response_text, provider_name).
        Tries up to *max_fallbacks* providers before raising.
        """
        if ZERO_COST_MODE:
            logger.debug("ZERO_COST_MODE active — only free providers will be used.")

        start = 0
        tried: list[str] = []

        for _ in range(max_fallbacks):
            provider, idx = self._get_available_provider(start)
            if provider is None:
                break

            tried.append(provider.name)
            attempt_delay = 1.0

            for attempt in range(3):
                try:
                    # Rate-limit only when the limiter is initialised (skipped in tests)
                    if hasattr(self, "_rate_limiter"):
                        self._rate_limiter.wait()
                    response = provider.complete(prompt, system=system)
                    if not response:
                        raise ValueError("Empty provider response")
                    if hasattr(self, "events"):
                        self.events.append(("ai", provider.name, provider.model_name, True, False))
                    self._active_provider = provider
                    if idx != self._active_index:
                        _switch_history.append({
                            "from": self._providers[self._active_index].name if self._active_index < len(self._providers) else "none",
                            "to": provider.name,
                            "reason": "previous provider unavailable",
                            "ts": time.time(),
                        })
                        self._active_index = idx
                    return response, provider.name
                except Exception as exc:
                    if hasattr(self, "events"):
                        self.events.append(("ai", provider.name, provider.model_name, False, _is_quota_error(exc)))
                    if _is_quota_error(exc):
                        logger.warning(
                            "%s quota/rate-limit hit (attempt %d). Backoff %.1fs…",
                            provider.name, attempt + 1, attempt_delay,
                        )
                        if attempt < 2:
                            time.sleep(attempt_delay)
                            attempt_delay *= 2
                            continue
                        logger.warning("%s quota exhausted — switching provider.", provider.name)
                        _switch_history.append({
                            "from": provider.name, "to": "next",
                            "reason": "quota exhausted", "ts": time.time(),
                        })
                        break
                    else:
                        logger.error("%s error: %s", provider.name, type(exc).__name__)
                        break

            start = idx + 1

        raise RuntimeError(
            f"All AI providers exhausted. Tried: {tried}. "
            "Configure at least one provider or start Ollama locally."
        )

    @property
    def active_provider_name(self) -> str:
        return self._active_provider.name if self._active_provider else "none"

    @property
    def active_model_name(self) -> str:
        return self._active_provider.model_name if self._active_provider else "none"

    def provider_status(self) -> list[dict]:
        return [
            {
                "name": p.name,
                "available": p.is_available(),
                "model": p.model_name if hasattr(p, "model_name") else "",
            }
            for p in self._providers
        ]

    def switch_history(self) -> list[dict]:
        return list(_switch_history)
