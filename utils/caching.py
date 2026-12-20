"""
Disk-backed cache for search queries and fetched page content.
Uses a simple JSON file per cache namespace.
"""
from __future__ import annotations

import json
import hashlib
import os
import time
from pathlib import Path
from typing import Any, Optional

from config.settings import CACHE_TTL_HOURS
from contextvars import ContextVar
run_ttl = ContextVar("run_ttl", default=CACHE_TTL_HOURS)

# Always store cache relative to this file's location (project root/data/cache)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = _PROJECT_ROOT / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _cache_path(namespace: str) -> Path:
    return CACHE_DIR / f"{namespace}.json"


def _load(namespace: str) -> dict:
    path = _cache_path(namespace)
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _save(namespace: str, data: dict) -> None:
    path = _cache_path(namespace)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _make_key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def get(namespace: str, key: str) -> Optional[Any]:
    """Return cached value if present and not expired."""
    store = _load(namespace)
    hashed = _make_key(key)
    entry = store.get(hashed)
    if not entry:
        return None
    ttl_seconds = run_ttl.get() * 3600
    if time.time() - entry.get("ts", 0) > ttl_seconds:
        return None
    return entry.get("value")


def set(namespace: str, key: str, value: Any) -> None:
    """Write value into the cache."""
    store = _load(namespace)
    hashed = _make_key(key)
    store[hashed] = {"value": value, "ts": time.time(), "raw_key": key[:200]}
    _save(namespace, store)


def clear_namespace(namespace: str) -> None:
    path = _cache_path(namespace)
    if path.exists():
        path.unlink()


def cache_stats() -> dict:
    stats = {}
    for f in CACHE_DIR.glob("*.json"):
        store = _load(f.stem)
        total = len(store)
        expired = sum(
            1 for v in store.values()
            if time.time() - v.get("ts", 0) > CACHE_TTL_HOURS * 3600
        )
        stats[f.stem] = {"total": total, "expired": expired, "valid": total - expired}
    return stats


def recent_search_hits():
    """Reuse unexpired public evidence across related role searches."""
    cutoff = time.time() - run_ttl.get() * 3600
    for entry in _load("search").values():
        if entry.get("ts", 0) >= cutoff:
            yield from entry.get("value") or []
