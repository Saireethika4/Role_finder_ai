"""
Groq free-tier AI provider (OpenAI-compatible API).
"""
from __future__ import annotations

import logging
from config.settings import free_account
from config.settings import GROQ_API_KEY, GROQ_MODEL, ZERO_COST_MODE

logger = logging.getLogger(__name__)


class GroqProvider:
    name = "groq"

    def __init__(self) -> None:
        self._model_name = GROQ_MODEL

    def is_available(self) -> bool:
        if not free_account(self.name) or not GROQ_API_KEY:
            return False
        try:
            from groq import Groq  # type: ignore
            return True
        except ImportError:
            logger.warning("groq package not installed.")
            return False

    def complete(self, prompt: str, system: str = "") -> str:
        if not self.is_available():
            raise RuntimeError("Free account unavailable")
        if ZERO_COST_MODE and not GROQ_API_KEY:
            raise RuntimeError("GroqProvider: no API key — skipping in ZERO_COST_MODE.")

        from groq import Groq  # type: ignore
        client = Groq(api_key=GROQ_API_KEY, max_retries=0, timeout=25)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=self._model_name,
            messages=messages,
            temperature=0.2,
        )
        return response.choices[0].message.content.strip()

    @property
    def model_name(self) -> str:
        return self._model_name
