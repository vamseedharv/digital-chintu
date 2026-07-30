"""Unit tests for MetricsCollector (044_Monitoring) — driven by an
injectable fake clock so window-trimming/rate math is deterministic,
never a real `time.sleep()`.
"""

from app.core.metrics import MetricsCollector


class _FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self._now = start

    def __call__(self) -> float:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += seconds


class TestRecordAndSnapshot:
    def test_a_fresh_collector_reports_zeroed_metrics(self) -> None:
        collector = MetricsCollector(clock=_FakeClock())

        snapshot = collector.snapshot()

        assert snapshot.requests_total == 0
        assert snapshot.errors_total == 0
        assert snapshot.error_rate == 0.0
        assert snapshot.requests_per_minute == 0.0
        assert snapshot.errors_per_minute == 0.0
        assert snapshot.requests_by_status_class == {}

    def test_requests_total_increments_per_record_call(self) -> None:
        clock = _FakeClock()
        collector = MetricsCollector(clock=clock)

        collector.record(200)
        collector.record(200)
        collector.record(404)

        assert collector.snapshot().requests_total == 3

    def test_requests_by_status_class_buckets_by_leading_digit(self) -> None:
        collector = MetricsCollector(clock=_FakeClock())

        collector.record(200)
        collector.record(201)
        collector.record(301)
        collector.record(404)
        collector.record(422)
        collector.record(500)

        snapshot = collector.snapshot()
        assert snapshot.requests_by_status_class == {"2xx": 2, "3xx": 1, "4xx": 2, "5xx": 1}

    def test_errors_total_counts_only_5xx(self) -> None:
        collector = MetricsCollector(clock=_FakeClock())

        collector.record(200)
        collector.record(404)
        collector.record(500)
        collector.record(503)

        assert collector.snapshot().errors_total == 2

    def test_error_rate_is_errors_over_total_requests_lifetime(self) -> None:
        collector = MetricsCollector(clock=_FakeClock())

        collector.record(200)
        collector.record(200)
        collector.record(200)
        collector.record(500)

        assert collector.snapshot().error_rate == 0.25

    def test_uptime_reflects_the_injected_clock(self) -> None:
        clock = _FakeClock(start=100.0)
        collector = MetricsCollector(clock=clock)

        clock.advance(30.0)

        assert collector.snapshot().uptime_seconds == 30.0


class TestRollingWindow:
    def test_requests_per_minute_scales_the_60_second_window_count(self) -> None:
        clock = _FakeClock()
        collector = MetricsCollector(clock=clock)

        for _ in range(30):
            collector.record(200)

        # 30 requests inside the 60s window -> 30 requests/minute exactly.
        assert collector.snapshot().requests_per_minute == 30.0

    def test_entries_older_than_the_window_are_excluded_from_the_rate(self) -> None:
        clock = _FakeClock()
        collector = MetricsCollector(clock=clock)

        collector.record(200)
        clock.advance(61.0)
        collector.record(200)

        snapshot = collector.snapshot()
        # Lifetime total still counts both...
        assert snapshot.requests_total == 2
        # ...but only the second (recent) request is inside the window.
        assert snapshot.requests_per_minute == 1.0

    def test_errors_per_minute_only_counts_5xx_within_the_window(self) -> None:
        clock = _FakeClock()
        collector = MetricsCollector(clock=clock)

        collector.record(500)
        collector.record(200)
        clock.advance(61.0)
        collector.record(200)

        # The 500 aged out of the window; nothing recent is a 5xx.
        assert collector.snapshot().errors_per_minute == 0.0

    def test_a_stale_snapshot_after_a_long_idle_period_reports_a_zero_rate(self) -> None:
        clock = _FakeClock()
        collector = MetricsCollector(clock=clock)

        for _ in range(10):
            collector.record(200)
        clock.advance(3600.0)

        snapshot = collector.snapshot()
        assert snapshot.requests_per_minute == 0.0
        assert snapshot.requests_total == 10


class TestBoundedMemory:
    def test_window_deque_does_not_grow_unbounded_under_a_traffic_burst(self) -> None:
        collector = MetricsCollector(clock=_FakeClock())

        for _ in range(5000):
            collector.record(200)

        assert len(collector._recent) <= 2000
        # Lifetime counter is unaffected by the bounded window.
        assert collector.snapshot().requests_total == 5000
