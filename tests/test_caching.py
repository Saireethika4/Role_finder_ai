"""
Unit tests for the caching utility.
"""
import pytest
import time
from unittest.mock import patch


class TestCaching:
    def test_set_and_get(self):
        from utils.caching import get, set, clear_namespace
        clear_namespace("_test")
        set("_test", "mykey", {"data": 42})
        result = get("_test", "mykey")
        assert result == {"data": 42}
        clear_namespace("_test")

    def test_miss_returns_none(self):
        from utils.caching import get, clear_namespace
        clear_namespace("_test2")
        result = get("_test2", "nonexistent_key_xyz")
        assert result is None

    def test_expired_returns_none(self):
        from utils.caching import get, set, clear_namespace, _make_key, _load, _save
        import json
        import os

        namespace = "_test_ttl"
        clear_namespace(namespace)
        # Manually write an expired entry
        hashed = _make_key("old_key")
        store = {hashed: {"value": "old_value", "ts": time.time() - 999999, "raw_key": "old_key"}}
        from utils.caching import _cache_path
        with open(_cache_path(namespace), "w") as f:
            json.dump(store, f)

        result = get(namespace, "old_key")
        assert result is None
        clear_namespace(namespace)

    def test_overwrite(self):
        from utils.caching import get, set, clear_namespace
        clear_namespace("_test3")
        set("_test3", "k", "v1")
        set("_test3", "k", "v2")
        assert get("_test3", "k") == "v2"
        clear_namespace("_test3")
