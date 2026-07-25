"""Integration tests for durable context memory (033_Context_Memory). See
docs/features/033_Context_Memory.md — household-wide, same as Settings,
no per-user scoping (037_User_Profiles, unstarted)."""

from contextlib import contextmanager

from fastapi.testclient import TestClient

from app.db.session import get_db
from app.domain.intent import IntentHandler
from app.repositories.context_memory_repository import ContextMemoryRepository
from app.services.context_memory_service import ContextMemoryService
from app.services.intent_router_service import IntentRouterService


def test_get_returns_404_for_an_unknown_key(client: TestClient) -> None:
    response = client.get("/api/v1/context/favorite_team")

    assert response.status_code == 404


def test_put_then_get_returns_the_stored_fact(client: TestClient) -> None:
    put_response = client.put(
        "/api/v1/context/favorite_team",
        json={"value": "Warriors", "source": "intent:favorite_team"},
    )
    assert put_response.status_code == 200
    body = put_response.json()
    assert body["key"] == "favorite_team"
    assert body["value"] == "Warriors"
    assert body["source"] == "intent:favorite_team"
    assert body["created_at"]
    assert body["updated_at"]

    get_response = client.get("/api/v1/context/favorite_team")
    assert get_response.status_code == 200
    assert get_response.json()["value"] == "Warriors"


def test_put_without_a_source_stores_null(client: TestClient) -> None:
    response = client.put("/api/v1/context/favorite_team", json={"value": "Warriors"})

    assert response.status_code == 200
    assert response.json()["source"] is None


def test_put_on_an_existing_key_overwrites_it(client: TestClient) -> None:
    client.put("/api/v1/context/favorite_team", json={"value": "Warriors"})

    response = client.put("/api/v1/context/favorite_team", json={"value": "Celtics"})

    assert response.status_code == 200
    assert response.json()["value"] == "Celtics"


def test_put_rejects_a_blank_value(client: TestClient) -> None:
    response = client.put("/api/v1/context/favorite_team", json={"value": "   "})

    assert response.status_code == 422


def test_put_rejects_an_overly_long_value(client: TestClient) -> None:
    response = client.put("/api/v1/context/favorite_team", json={"value": "x" * 1001})

    assert response.status_code == 422


def test_get_rejects_a_blank_key(client: TestClient) -> None:
    response = client.get("/api/v1/context/%20%20")

    assert response.status_code == 422


def test_list_returns_every_stored_fact(client: TestClient) -> None:
    client.put("/api/v1/context/favorite_team", json={"value": "Warriors"})
    client.put("/api/v1/context/favorite_color", json={"value": "blue"})

    response = client.get("/api/v1/context")

    assert response.status_code == 200
    keys = {fact["key"] for fact in response.json()["facts"]}
    assert keys == {"favorite_team", "favorite_color"}


def test_list_returns_an_empty_list_when_nothing_is_stored(client: TestClient) -> None:
    response = client.get("/api/v1/context")

    assert response.status_code == 200
    assert response.json() == {"facts": []}


def test_delete_removes_an_existing_fact(client: TestClient) -> None:
    client.put("/api/v1/context/favorite_team", json={"value": "Warriors"})

    delete_response = client.delete("/api/v1/context/favorite_team")
    assert delete_response.status_code == 204

    get_response = client.get("/api/v1/context/favorite_team")
    assert get_response.status_code == 404


def test_delete_returns_404_for_an_unknown_key(client: TestClient) -> None:
    response = client.delete("/api/v1/context/never-seen")

    assert response.status_code == 404


def test_delete_all_removes_every_fact_and_reports_the_count(client: TestClient) -> None:
    client.put("/api/v1/context/favorite_team", json={"value": "Warriors"})
    client.put("/api/v1/context/favorite_color", json={"value": "blue"})

    response = client.delete("/api/v1/context")

    assert response.status_code == 200
    assert response.json() == {"deleted_count": 2}
    assert client.get("/api/v1/context").json() == {"facts": []}


def test_delete_all_reports_zero_when_nothing_is_stored(client: TestClient) -> None:
    response = client.delete("/api/v1/context")

    assert response.status_code == 200
    assert response.json() == {"deleted_count": 0}


def test_openapi_schema_documents_the_context_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/context"]
    assert "delete" in paths["/api/v1/context"]
    assert "get" in paths["/api/v1/context/{key}"]
    assert "put" in paths["/api/v1/context/{key}"]
    assert "delete" in paths["/api/v1/context/{key}"]


def test_a_registered_intent_handler_can_recall_a_stored_context_fact(client: TestClient) -> None:
    """Proves 033's own deliverable — 'retrievable by the intent router' —
    without shipping a new built-in intent (that would be a future
    feature; see docs/features/033_Context_Memory.md's Non-goals). This
    handler is test-only scaffolding, registered on a throwaway
    IntentRouterService, not on the app's real one — it resolves
    ContextMemoryService the same way a real Phase 4/5 handler would,
    exactly the pattern app/main.py's _make_app_name_resolver already
    established for Settings."""
    client.put("/api/v1/context/favorite_team", json={"value": "Warriors"})

    db_dependency = client.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    with contextmanager(db_dependency)() as db:
        context_memory = ContextMemoryService(ContextMemoryRepository(db))

        def handle(_text: str) -> str:
            fact = context_memory.recall("favorite_team")
            return f"Your favorite team is {fact.value}." if fact else "I don't know yet."

        router_service = IntentRouterService()
        router_service.register(
            IntentHandler(
                name="favorite_team",
                matcher=lambda text: "favorite team" in text,
                handle=handle,
            )
        )

        result = router_service.route("what's my favorite team")

    assert result.recognized is True
    assert result.response_text == "Your favorite team is Warriors."
