"""Integration tests for SecurityHeadersMiddleware (040_Web_App) — exercised
against the real HTTP layer, on both a plain success response and an error
response, since middleware-added headers must survive FastAPI's own
exception handling either way.
"""

from fastapi.testclient import TestClient


def test_security_headers_are_present_on_a_successful_response(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert (
        response.headers.get("Permissions-Policy")
        == "geolocation=(), microphone=(self), camera=()"
    )


def test_security_headers_are_present_on_an_error_response(client: TestClient) -> None:
    response = client.get("/api/v1/reminders/999999")

    assert response.status_code == 404
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"


def test_no_strict_transport_security_header_is_set(client: TestClient) -> None:
    # Deliberate: this app doesn't know whether it's served directly over
    # plain HTTP or behind a TLS-terminating reverse proxy — see
    # app/core/security_headers.py's own module docstring.
    response = client.get("/api/v1/health")

    assert "Strict-Transport-Security" not in response.headers
