from datetime import UTC, datetime, timedelta

from app.core.sessions import InMemorySessionStore


class _FakeClock:
    """Injectable clock so expiry tests never need a real `sleep()`."""

    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


class TestCreate:
    def test_returns_a_session_id_that_resolves_to_the_stored_payload(self) -> None:
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60)

        session_id = store.create(42)

        assert store.get(session_id) == 42

    def test_two_creates_return_different_session_ids(self) -> None:
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60)

        first = store.create(1)
        second = store.create(2)

        assert first != second

    def test_create_accepts_none_as_a_payload_without_raising(self) -> None:
        # A caller that only cares about session *presence* (like
        # AdminAuthService used to, before switching to a bool payload —
        # see that class's own comment on why get() can't disambiguate
        # "no such session" from "a real session whose payload is None")
        # must still be able to construct a session id successfully.
        store: InMemorySessionStore[None] = InMemorySessionStore(ttl_seconds=60)

        session_id = store.create(None)

        assert isinstance(session_id, str) and session_id


class TestGet:
    def test_an_unknown_session_id_returns_none(self) -> None:
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60)

        assert store.get("never-issued") is None

    def test_none_id_returns_none(self) -> None:
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60)

        assert store.get(None) is None


class TestDestroy:
    def test_a_destroyed_session_no_longer_resolves(self) -> None:
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60)
        session_id = store.create(1)

        store.destroy(session_id)

        assert store.get(session_id) is None

    def test_destroying_an_unknown_session_does_not_raise(self) -> None:
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60)

        store.destroy("never-issued")


class TestSlidingExpiry:
    def test_a_session_expires_after_ttl_seconds_of_inactivity(self) -> None:
        clock = _FakeClock()
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60, clock=clock)
        session_id = store.create(1)

        clock.advance(61)

        assert store.get(session_id) is None

    def test_a_session_survives_a_get_within_the_ttl_window(self) -> None:
        clock = _FakeClock()
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60, clock=clock)
        session_id = store.create(1)

        clock.advance(59)

        assert store.get(session_id) == 1

    def test_getting_before_expiry_resets_the_ttl_window(self) -> None:
        clock = _FakeClock()
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60, clock=clock)
        session_id = store.create(1)

        clock.advance(59)
        assert store.get(session_id) == 1
        clock.advance(59)

        assert store.get(session_id) == 1

    def test_expiring_one_session_does_not_affect_another(self) -> None:
        clock = _FakeClock()
        store: InMemorySessionStore[int] = InMemorySessionStore(ttl_seconds=60, clock=clock)
        stale = store.create(1)
        clock.advance(30)
        fresh = store.create(2)
        clock.advance(31)

        assert store.get(stale) is None
        assert store.get(fresh) == 2
