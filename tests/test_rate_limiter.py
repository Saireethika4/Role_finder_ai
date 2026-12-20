"""
Tests for rate_limiter — no real sleeping.
"""
import pytest
import time
from unittest.mock import patch


class TestRateLimiter:
    def test_wait_called_when_too_fast(self):
        from utils.rate_limiter import RateLimiter
        limiter = RateLimiter(calls_per_minute=60)  # 1 call/sec
        limiter._last_call = time.time()             # just called

        sleep_calls = []
        with patch("utils.rate_limiter.time.sleep", side_effect=lambda s: sleep_calls.append(s)):
            limiter.wait()

        # should have slept some positive amount
        assert len(sleep_calls) == 1
        assert sleep_calls[0] > 0

    def test_no_wait_when_sufficient_time_elapsed(self):
        from utils.rate_limiter import RateLimiter
        limiter = RateLimiter(calls_per_minute=60)
        limiter._last_call = time.time() - 10        # called 10s ago

        sleep_calls = []
        with patch("utils.rate_limiter.time.sleep", side_effect=lambda s: sleep_calls.append(s)):
            limiter.wait()

        assert len(sleep_calls) == 0

    def test_last_call_updated(self):
        from utils.rate_limiter import RateLimiter
        limiter = RateLimiter(calls_per_minute=120)
        limiter._last_call = 0
        with patch("utils.rate_limiter.time.sleep"):
            limiter.wait()
        assert limiter._last_call > 0


class TestRetryWithBackoff:
    def test_succeeds_on_first_try(self):
        from utils.rate_limiter import retry_with_backoff

        @retry_with_backoff(max_retries=3)
        def always_works():
            return "ok"

        assert always_works() == "ok"

    def test_retries_then_succeeds(self):
        from utils.rate_limiter import retry_with_backoff

        attempt = [0]

        @retry_with_backoff(max_retries=3, base_delay=0.0)
        def fails_twice():
            attempt[0] += 1
            if attempt[0] < 3:
                raise ValueError("fail")
            return "recovered"

        with patch("utils.rate_limiter.time.sleep"):
            result = fails_twice()

        assert result == "recovered"
        assert attempt[0] == 3

    def test_raises_after_all_retries(self):
        from utils.rate_limiter import retry_with_backoff

        @retry_with_backoff(max_retries=2, base_delay=0.0)
        def always_fails():
            raise RuntimeError("permanent")

        with patch("utils.rate_limiter.time.sleep"):
            with pytest.raises(RuntimeError, match="permanent"):
                always_fails()

    def test_specific_exception_type(self):
        from utils.rate_limiter import retry_with_backoff

        @retry_with_backoff(max_retries=2, base_delay=0.0,
                            exceptions=(ValueError,))
        def raises_value_error():
            raise ValueError("specific")

        with patch("utils.rate_limiter.time.sleep"):
            with pytest.raises(ValueError):
                raises_value_error()
