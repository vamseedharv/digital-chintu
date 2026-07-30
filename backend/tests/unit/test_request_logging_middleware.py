"""Unit tests for RequestLoggingMiddleware's metrics recording
(044_Monitoring) — driven directly via `.dispatch()`, not a full
TestClient request cycle: `starlette.testclient.TestClient` re-raises
server exceptions by default rather than returning a real `500`
`Response`, so the except-branch/synthetic-500 behavior can't be
exercised end-to-end through it (see
tests/integration/test_admin_metrics_api.py's own note). Request-id/
access-log behavior itself is already covered at the integration level
by tests/integration/test_admin_logs_api.py (043_Logging); this file is
scoped to what's new here — metrics.
"""

import pytest
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import Receive, Scope, Send

from app.core.metrics import MetricsCollector
from app.core.request_logging import RequestLoggingMiddleware


async def _dummy_asgi_app(scope: Scope, receive: Receive, send: Send) -> None:
    raise AssertionError("the dummy ASGI app should never actually be invoked in these tests")


def _make_request(path: str = "/api/v1/test") -> Request:
    scope: Scope = {"type": "http", "method": "GET", "path": path, "headers": []}
    return Request(scope)


class TestSuccessPath:
    @pytest.mark.asyncio
    async def test_records_the_responses_own_status_code(self) -> None:
        collector = MetricsCollector()
        middleware = RequestLoggingMiddleware(_dummy_asgi_app, metrics_collector=collector)

        async def call_next(request: Request) -> Response:
            return Response(status_code=201)

        response = await middleware.dispatch(_make_request(), call_next)

        assert response.status_code == 201
        assert collector.snapshot().requests_by_status_class == {"2xx": 1}

    @pytest.mark.asyncio
    async def test_a_4xx_response_does_not_count_toward_errors_total(self) -> None:
        collector = MetricsCollector()
        middleware = RequestLoggingMiddleware(_dummy_asgi_app, metrics_collector=collector)

        async def call_next(request: Request) -> Response:
            return Response(status_code=404)

        await middleware.dispatch(_make_request(), call_next)

        snapshot = collector.snapshot()
        assert snapshot.requests_by_status_class == {"4xx": 1}
        assert snapshot.errors_total == 0

    @pytest.mark.asyncio
    async def test_sets_an_x_request_id_response_header(self) -> None:
        collector = MetricsCollector()
        middleware = RequestLoggingMiddleware(_dummy_asgi_app, metrics_collector=collector)

        async def call_next(request: Request) -> Response:
            return Response(status_code=200)

        response = await middleware.dispatch(_make_request(), call_next)

        assert response.headers["X-Request-ID"]


class TestExceptionPath:
    @pytest.mark.asyncio
    async def test_an_unhandled_exception_is_recorded_as_a_synthetic_500(self) -> None:
        collector = MetricsCollector()
        middleware = RequestLoggingMiddleware(_dummy_asgi_app, metrics_collector=collector)

        async def call_next(request: Request) -> Response:
            raise RuntimeError("boom")

        with pytest.raises(RuntimeError):
            await middleware.dispatch(_make_request(), call_next)

        snapshot = collector.snapshot()
        assert snapshot.requests_by_status_class == {"5xx": 1}
        assert snapshot.errors_total == 1

    @pytest.mark.asyncio
    async def test_the_original_exception_still_propagates(self) -> None:
        collector = MetricsCollector()
        middleware = RequestLoggingMiddleware(_dummy_asgi_app, metrics_collector=collector)

        async def call_next(request: Request) -> Response:
            raise ValueError("original failure")

        with pytest.raises(ValueError, match="original failure"):
            await middleware.dispatch(_make_request(), call_next)
