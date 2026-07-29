"""Verifies GZipMiddleware (038_Mobile_API, app/main.py) actually
compresses a response above its size threshold — a real "payload size
for constrained connections" win for every client, not just a future
mobile one. `/openapi.json` is used as a real, already-large response
(tens of KB) rather than constructing one artificially.
"""

from fastapi.testclient import TestClient


def test_a_large_response_is_gzip_compressed(client: TestClient) -> None:
    response = client.get("/openapi.json", headers={"Accept-Encoding": "gzip"})

    assert response.status_code == 200
    assert response.headers.get("content-encoding") == "gzip"


def test_a_tiny_response_is_not_compressed(client: TestClient) -> None:
    # Below GZipMiddleware's minimum_size — compressing it would only
    # add overhead, not save bytes.
    response = client.get("/api/v1/health", headers={"Accept-Encoding": "gzip"})

    assert response.status_code == 200
    assert response.headers.get("content-encoding") != "gzip"


def test_a_client_that_does_not_accept_gzip_gets_an_uncompressed_response(
    client: TestClient,
) -> None:
    response = client.get("/openapi.json", headers={"Accept-Encoding": "identity"})

    assert response.status_code == 200
    assert response.headers.get("content-encoding") != "gzip"
