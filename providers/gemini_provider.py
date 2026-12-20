"""
Google Gemini free-tier AI provider.
Uses the generateContent REST API.
"""
from __future__ import annotations

import logging
from typing import Optional

from config.settings import GEMINI_API_KEY, GEMINI_MODEL, ZERO_COST_MODE

logger = logging.getLogger(__name__)


class GeminiProvider:
    name = "gemini"

    def __init__(self) -> None:
        self._available: Optional[bool] = None
        self._model_name = GEMINI_MODEL
        self._client = None

    # ── Availability ───────────────────────────────────────────────────────────

    def is_available(self) -> bool:
        from config.settings import free_account
        return bool(GEMINI_API_KEY and free_account(self.name))

    def complete(self, prompt: str, system: str = "") -> str:
        import requests
        if not self.is_available():
            raise RuntimeError("Free Gemini account unavailable")
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self._model_name}:generateContent",
            headers={"x-goog-api-key": GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": system + "\n" + prompt}]}]},
            timeout=25, allow_redirects=False)
        response.raise_for_status()
        return response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

    @property
    def model_name(self) -> str:
        return self._model_name
