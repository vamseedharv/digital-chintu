from datetime import UTC, datetime, timedelta

from app.services.session_memory_service import SessionMemoryService


class _FakeClock:
    """Injectable clock so eviction/TTL tests never need a real `sleep()`."""

    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


def _record(
    service: SessionMemoryService,
    session_id: str,
    *,
    utterance: str = "hi",
    recognized: bool = True,
    intent_name: str | None = "greeting",
    response_text: str = "Hello!",
) -> None:
    service.record_turn(
        session_id,
        utterance=utterance,
        recognized=recognized,
        intent_name=intent_name,
        response_text=response_text,
    )


class TestRecordAndReadTurns:
    def test_a_recorded_turn_is_returned_by_get_recent_turns(self) -> None:
        service = SessionMemoryService()
        _record(service, "s1", utterance="hello", intent_name="greeting", response_text="Hi!")

        turns = service.get_recent_turns("s1")

        assert len(turns) == 1
        assert turns[0].utterance == "hello"
        assert turns[0].recognized is True
        assert turns[0].intent_name == "greeting"
        assert turns[0].response_text == "Hi!"

    def test_an_unknown_session_has_no_turns(self) -> None:
        service = SessionMemoryService()

        assert service.get_recent_turns("never-seen") == []

    def test_turns_are_returned_oldest_first(self) -> None:
        service = SessionMemoryService()
        _record(service, "s1", utterance="first")
        _record(service, "s1", utterance="second")

        turns = service.get_recent_turns("s1")

        assert [turn.utterance for turn in turns] == ["first", "second"]

    def test_sessions_are_tracked_independently(self) -> None:
        service = SessionMemoryService()
        _record(service, "s1", utterance="from s1")
        _record(service, "s2", utterance="from s2")

        assert [turn.utterance for turn in service.get_recent_turns("s1")] == ["from s1"]
        assert [turn.utterance for turn in service.get_recent_turns("s2")] == ["from s2"]


class TestMaxTurnsEviction:
    def test_oldest_turn_is_dropped_once_max_turns_is_exceeded(self) -> None:
        service = SessionMemoryService(max_turns=2)
        _record(service, "s1", utterance="one")
        _record(service, "s1", utterance="two")
        _record(service, "s1", utterance="three")

        turns = service.get_recent_turns("s1")

        assert [turn.utterance for turn in turns] == ["two", "three"]


class TestActiveIntent:
    def test_a_recognized_turn_sets_the_active_intent(self) -> None:
        service = SessionMemoryService()
        _record(service, "s1", recognized=True, intent_name="greeting")

        assert service.get_active_intent("s1") == "greeting"

    def test_an_unknown_session_has_no_active_intent(self) -> None:
        service = SessionMemoryService()

        assert service.get_active_intent("never-seen") is None

    def test_a_later_recognized_turn_overwrites_the_active_intent(self) -> None:
        service = SessionMemoryService()
        _record(service, "s1", recognized=True, intent_name="greeting")
        _record(service, "s1", recognized=True, intent_name="what_time_is_it")

        assert service.get_active_intent("s1") == "what_time_is_it"

    def test_an_unrecognized_turn_does_not_clear_the_active_intent(self) -> None:
        service = SessionMemoryService()
        _record(service, "s1", recognized=True, intent_name="greeting")
        _record(service, "s1", recognized=False, intent_name=None, response_text="huh?")

        assert service.get_active_intent("s1") == "greeting"

    def test_an_unrecognized_turn_before_any_match_leaves_no_active_intent(self) -> None:
        service = SessionMemoryService()
        _record(service, "s1", recognized=False, intent_name=None)

        assert service.get_active_intent("s1") is None


class TestTtlEviction:
    def test_a_session_is_evicted_after_ttl_seconds_of_inactivity(self) -> None:
        clock = _FakeClock()
        service = SessionMemoryService(ttl_seconds=60, clock=clock)
        _record(service, "s1")

        clock.advance(61)

        assert service.get_recent_turns("s1") == []
        assert service.get_active_intent("s1") is None

    def test_a_session_survives_access_within_the_ttl_window(self) -> None:
        clock = _FakeClock()
        service = SessionMemoryService(ttl_seconds=60, clock=clock)
        _record(service, "s1")

        clock.advance(59)

        assert len(service.get_recent_turns("s1")) == 1

    def test_a_new_turn_before_expiry_resets_the_ttl_window(self) -> None:
        clock = _FakeClock()
        service = SessionMemoryService(ttl_seconds=60, clock=clock)
        _record(service, "s1", utterance="first")

        clock.advance(59)
        _record(service, "s1", utterance="second")
        clock.advance(59)

        turns = service.get_recent_turns("s1")
        assert [turn.utterance for turn in turns] == ["first", "second"]

    def test_expiring_one_session_does_not_affect_another(self) -> None:
        clock = _FakeClock()
        service = SessionMemoryService(ttl_seconds=60, clock=clock)
        _record(service, "stale")
        clock.advance(30)
        _record(service, "fresh")
        clock.advance(31)

        assert service.get_recent_turns("stale") == []
        assert len(service.get_recent_turns("fresh")) == 1


class TestClearSession:
    def test_clear_session_removes_turns_and_active_intent_immediately(self) -> None:
        service = SessionMemoryService()
        _record(service, "s1")

        service.clear_session("s1")

        assert service.get_recent_turns("s1") == []
        assert service.get_active_intent("s1") is None

    def test_clearing_an_unknown_session_does_not_raise(self) -> None:
        service = SessionMemoryService()

        service.clear_session("never-seen")
