from datetime import UTC, datetime, timedelta

from app.core.rate_limit import RateLimiter


class _FakeClock:
    """Injectable clock so window-expiry tests never need a real `sleep()`,
    mirroring test_admin_auth_service.py's own precedent."""

    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


class TestAllow:
    def test_allows_requests_up_to_the_limit(self) -> None:
        limiter = RateLimiter(max_requests=3, window_seconds=60)

        assert limiter.allow("1.2.3.4") is True
        assert limiter.allow("1.2.3.4") is True
        assert limiter.allow("1.2.3.4") is True

    def test_rejects_requests_beyond_the_limit_within_the_same_window(self) -> None:
        limiter = RateLimiter(max_requests=2, window_seconds=60)

        assert limiter.allow("1.2.3.4") is True
        assert limiter.allow("1.2.3.4") is True
        assert limiter.allow("1.2.3.4") is False

    def test_continuing_to_call_while_rejected_stays_rejected(self) -> None:
        """A caller retrying mid-window doesn't get a fresh window by
        just calling allow() again — every call counts, even rejected
        ones."""
        limiter = RateLimiter(max_requests=1, window_seconds=60)

        assert limiter.allow("1.2.3.4") is True
        assert limiter.allow("1.2.3.4") is False
        assert limiter.allow("1.2.3.4") is False
        assert limiter.allow("1.2.3.4") is False

    def test_keys_are_isolated_from_each_other(self) -> None:
        limiter = RateLimiter(max_requests=1, window_seconds=60)

        assert limiter.allow("1.2.3.4") is True
        assert limiter.allow("5.6.7.8") is True
        assert limiter.allow("1.2.3.4") is False
        assert limiter.allow("5.6.7.8") is False

    def test_a_new_window_starts_once_window_seconds_have_elapsed(self) -> None:
        clock = _FakeClock()
        limiter = RateLimiter(max_requests=1, window_seconds=60, clock=clock)

        assert limiter.allow("1.2.3.4") is True
        assert limiter.allow("1.2.3.4") is False

        clock.advance(60)

        assert limiter.allow("1.2.3.4") is True

    def test_a_request_just_before_the_window_elapses_still_counts_against_it(self) -> None:
        clock = _FakeClock()
        limiter = RateLimiter(max_requests=1, window_seconds=60, clock=clock)

        assert limiter.allow("1.2.3.4") is True

        clock.advance(59)

        assert limiter.allow("1.2.3.4") is False


class TestReset:
    def test_reset_clears_the_window_for_that_key(self) -> None:
        limiter = RateLimiter(max_requests=1, window_seconds=60)
        limiter.allow("1.2.3.4")
        assert limiter.allow("1.2.3.4") is False

        limiter.reset("1.2.3.4")

        assert limiter.allow("1.2.3.4") is True

    def test_reset_does_not_affect_other_keys(self) -> None:
        limiter = RateLimiter(max_requests=1, window_seconds=60)
        limiter.allow("1.2.3.4")
        limiter.allow("5.6.7.8")

        limiter.reset("1.2.3.4")

        assert limiter.allow("5.6.7.8") is False

    def test_reset_of_an_unknown_key_does_not_raise(self) -> None:
        limiter = RateLimiter(max_requests=1, window_seconds=60)

        limiter.reset("never-seen")
