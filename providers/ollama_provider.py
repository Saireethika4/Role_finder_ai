"""
Ollama local model provider — no API key required.
"""
from __future__ import annotations

import logging
import requests
from config.settings import OLLAMA_BASE_URL, OLLAMA_MODEL

logger = logging.getLogger(__name__)


class OllamaProvider:
    name = "ollama"

    def __init__(self) -> None:
        self._model_name = OLLAMA_MODEL

    def is_available(self) -> bool:
        import time
        now = time.monotonic()
        if now >= getattr(self, "_next_probe", 0):
            self._ready = self._probe()
            self._next_probe = now + 60
        return self._ready

    def _probe(self) -> bool:
        try:
            resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2, allow_redirects=False)
            if resp.status_code == 200:
                models = [m["name"] for m in resp.json().get("models", [])]
                if any(m in (self._model_name, self._model_name + ":latest") and "cloud" not in m.lower() for m in models):
                    return True
                logger.warning(
                    "Ollama is running but model '%s' not found. Available: %s",
                    self._model_name, models,
                )
                # Still return True — user may pull the model; we try anyway
                return False
            return False
        except (requests.RequestException, ValueError):
            return False

    def complete(self, prompt: str, system: str = "") -> str:
        if not self.is_available():
            raise RuntimeError("No matching local model")
        payload = {
            "model": self._model_name,
            "prompt": f"{system}\n\n{prompt}" if system else prompt,
            "stream": False,
        }
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json=payload,
            timeout=60, allow_redirects=False,
        )
        resp.raise_for_status()
        return resp.json().get("response", "").strip()

    @property
    def model_name(self) -> str:
        return self._model_name

    def list_local_models(self) -> list[str]:
        try:
            resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
            if resp.status_code == 200:
                return [m["name"] for m in resp.json().get("models", [])]
        except Exception:
            pass
        return []
