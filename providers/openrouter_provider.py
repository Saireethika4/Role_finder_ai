"""
OpenRouter provider — uses only models explicitly marked as :free.
"""
from __future__ import annotations

import logging
from config.settings import free_account
import requests

from config.settings import OPENROUTER_API_KEY, OPENROUTER_FREE_MODELS, ZERO_COST_MODE

logger = logging.getLogger(__name__)

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterProvider:
    name = "openrouter"

    def __init__(self) -> None:
        self._active_model: str | None = None

    def is_available(self) -> bool:
        return free_account(self.name) and bool(OPENROUTER_API_KEY)

    def _select_model(self) -> str:
        """Return the first free model from the configured list."""
        for m in OPENROUTER_FREE_MODELS:
            if m.endswith(":free"):
                return m
        raise RuntimeError("No free OpenRouter models configured.")

    def complete(self, prompt: str, system: str = "") -> str:
        if not self.is_available():
            raise RuntimeError("Free account unavailable")
        if ZERO_COST_MODE and not OPENROUTER_API_KEY:
            raise RuntimeError("OpenRouterProvider: no key — skipping.")

        model = self._select_model()
        self._active_model = model

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/role-finder-ai",
            "X-Title": "Role Finder AI",
        }
        payload = {"model": model, "messages": messages, "temperature": 0.2}

        resp = requests.post(OPENROUTER_API_URL, json=payload, headers=headers, timeout=30, allow_redirects=False)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()

    @property
    def model_name(self) -> str:
        return self._active_model or OPENROUTER_FREE_MODELS[0]
