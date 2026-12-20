"""
Application settings loaded from environment variables.
All API keys are optional — the system works with local tools only.

Also configures the root logger so every module's logger.info/debug
calls produce visible output.
"""
from __future__ import annotations

import logging
import os
from dotenv import load_dotenv

load_dotenv()


# ── Zero-cost guard ────────────────────────────────────────────────────────────
ZERO_COST_MODE = True
LOCAL_ONLY = os.getenv("LOCAL_ONLY", "true").lower() == "true"
OFFLINE = os.getenv("OFFLINE", "false").lower() == "true"


def free_account(provider):
    """Remote calls require an explicit, billing-disabled account declaration."""
    return (not LOCAL_ONLY and not OFFLINE
            and os.getenv(provider.upper() + "_FREE_ONLY", "").lower() == "true")


# ── AI providers ──────────────────────────────────────────────────────────────
GEMINI_API_KEY:      str = os.getenv("GEMINI_API_KEY",      "")
GROQ_API_KEY:        str = os.getenv("GROQ_API_KEY",        "")
OPENROUTER_API_KEY:  str = os.getenv("OPENROUTER_API_KEY",  "")
OLLAMA_BASE_URL:     str = os.getenv("OLLAMA_BASE_URL",     "http://localhost:11434")
OLLAMA_MODEL:        str = os.getenv("OLLAMA_MODEL",        "llama3.2")

# ── Search providers ───────────────────────────────────────────────────────────
TAVILY_API_KEY:  str = os.getenv("TAVILY_API_KEY",  "")
EXA_API_KEY:     str = os.getenv("EXA_API_KEY",     "")
SEARXNG_BASE_URL: str = os.getenv("SEARXNG_BASE_URL", "http://localhost:8080")

# ── Database ───────────────────────────────────────────────────────────────────
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///role_finder.db")

# ── Agent behaviour ────────────────────────────────────────────────────────────
MAX_SEARCH_ATTEMPTS:  int = int(os.getenv("MAX_SEARCH_ATTEMPTS",  "5"))
CACHE_TTL_HOURS:      int = int(os.getenv("CACHE_TTL_HOURS",      "24"))
RESULT_FRESHNESS_DAYS: int = int(os.getenv("RESULT_FRESHNESS_DAYS", "7"))
MAX_CONCURRENT_TASKS: int = int(os.getenv("MAX_CONCURRENT_TASKS", "2"))

# ── Confidence thresholds ──────────────────────────────────────────────────────
CONFIDENCE_HIGH:   int = 85
CONFIDENCE_MEDIUM: int = 60

# ── Provider priority ──────────────────────────────────────────────────────────
AI_PROVIDER_PRIORITY: list[str] = [
    p.strip() for p in
    os.getenv("AI_PROVIDER_PRIORITY", "gemini,groq,openrouter,ollama").split(",")
]
SEARCH_PROVIDER_PRIORITY: list[str] = [
    p.strip() for p in
    os.getenv("SEARCH_PROVIDER_PRIORITY", "tavily,exa,searxng").split(",")
]

# ── Model names ────────────────────────────────────────────────────────────────
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GROQ_MODEL:   str = os.getenv("GROQ_MODEL",   "llama-3.3-70b-versatile")

OPENROUTER_FREE_MODELS: list[str] = [
    "meta-llama/llama-3.2-3b-instruct:free",
    "meta-llama/llama-3.1-8b-instruct:free",
    "mistralai/mistral-7b-instruct:free",
    "google/gemma-2-9b-it:free",
    "qwen/qwen-2-7b-instruct:free",
]

# ── App metadata ───────────────────────────────────────────────────────────────
from urllib.parse import urlsplit
for base in (OLLAMA_BASE_URL, SEARXNG_BASE_URL):
    if urlsplit(base).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Local services must use loopback URLs")
APP_NAME:    str = "ROLE FINDER AI"
if os.getenv("OPENROUTER_FREE_MODEL", "").endswith(":free"):
    OPENROUTER_FREE_MODELS.insert(0, os.environ["OPENROUTER_FREE_MODEL"])
APP_VERSION: str = "1.0.0"

# ── Logging — configure once at import time ────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)

# Silence noisy third-party loggers
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("trafilatura").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
