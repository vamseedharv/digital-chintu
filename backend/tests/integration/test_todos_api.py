"""Integration tests for todos (019_Todo). See docs/features/019_Todo.md."""

from fastapi.testclient import TestClient

_DUE_AT = "2026-01-01T09:00:00Z"


def test_create_returns_the_new_todo(client: TestClient) -> None:
    response = client.post(
        "/api/v1/todos",
        json={"title": "Buy milk", "description": "2%", "due_at": _DUE_AT},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Buy milk"
    assert body["description"] == "2%"
    assert body["due_at"] == "2026-01-01T09:00:00Z"
    assert body["completed"] is False
    assert isinstance(body["id"], int)


def test_create_without_a_due_date_stores_null(client: TestClient) -> None:
    response = client.post("/api/v1/todos", json={"title": "Buy milk"})

    assert response.status_code == 201
    assert response.json()["due_at"] is None


def test_create_without_a_description_stores_null(client: TestClient) -> None:
    response = client.post("/api/v1/todos", json={"title": "Buy milk"})

    assert response.status_code == 201
    assert response.json()["description"] is None


def test_create_rejects_a_blank_title(client: TestClient) -> None:
    response = client.post("/api/v1/todos", json={"title": "   "})

    assert response.status_code == 422


def test_create_rejects_an_overly_long_title(client: TestClient) -> None:
    response = client.post("/api/v1/todos", json={"title": "x" * 201})

    assert response.status_code == 422


def test_create_rejects_an_overly_long_description(client: TestClient) -> None:
    response = client.post(
        "/api/v1/todos", json={"title": "Buy milk", "description": "x" * 2001}
    )

    assert response.status_code == 422


def test_create_rejects_a_naive_due_at(client: TestClient) -> None:
    response = client.post(
        "/api/v1/todos", json={"title": "Buy milk", "due_at": "2026-01-01T09:00:00"}
    )

    assert response.status_code == 422


def test_get_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.get("/api/v1/todos/999999")

    assert response.status_code == 404


def test_get_returns_a_created_todo(client: TestClient) -> None:
    created = client.post("/api/v1/todos", json={"title": "Buy milk"}).json()

    response = client.get(f"/api/v1/todos/{created['id']}")

    assert response.status_code == 200
    assert response.json()["title"] == "Buy milk"


def test_list_returns_every_created_todo(client: TestClient) -> None:
    client.post("/api/v1/todos", json={"title": "first"})
    client.post("/api/v1/todos", json={"title": "second"})

    response = client.get("/api/v1/todos")

    assert response.status_code == 200
    titles = {t["title"] for t in response.json()["todos"]}
    assert titles == {"first", "second"}


def test_list_returns_an_empty_list_when_nothing_is_stored(client: TestClient) -> None:
    response = client.get("/api/v1/todos")

    assert response.status_code == 200
    assert response.json() == {"todos": []}


def test_update_changes_only_the_provided_fields(client: TestClient) -> None:
    created = client.post(
        "/api/v1/todos", json={"title": "Buy milk", "description": "2%", "due_at": _DUE_AT}
    ).json()

    response = client.patch(f"/api/v1/todos/{created['id']}", json={"title": "Buy oat milk"})

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Buy oat milk"
    assert body["description"] == "2%"
    assert body["due_at"] == "2026-01-01T09:00:00Z"


def test_update_can_mark_a_todo_completed(client: TestClient) -> None:
    created = client.post("/api/v1/todos", json={"title": "Buy milk"}).json()

    response = client.patch(f"/api/v1/todos/{created['id']}", json={"completed": True})

    assert response.status_code == 200
    assert response.json()["completed"] is True


def test_update_can_set_a_due_date(client: TestClient) -> None:
    created = client.post("/api/v1/todos", json={"title": "Buy milk"}).json()
    assert created["due_at"] is None

    response = client.patch(f"/api/v1/todos/{created['id']}", json={"due_at": _DUE_AT})

    assert response.status_code == 200
    assert response.json()["due_at"] == "2026-01-01T09:00:00Z"


def test_update_can_clear_a_due_date_by_sending_null(client: TestClient) -> None:
    created = client.post("/api/v1/todos", json={"title": "Buy milk", "due_at": _DUE_AT}).json()
    assert created["due_at"] is not None

    response = client.patch(f"/api/v1/todos/{created['id']}", json={"due_at": None})

    assert response.status_code == 200
    assert response.json()["due_at"] is None


def test_update_rejects_a_naive_due_at(client: TestClient) -> None:
    created = client.post("/api/v1/todos", json={"title": "Buy milk"}).json()

    response = client.patch(
        f"/api/v1/todos/{created['id']}",
        json={"due_at": "2026-01-02T09:00:00"},
    )

    assert response.status_code == 422


def test_update_rejects_an_overly_long_description(client: TestClient) -> None:
    created = client.post("/api/v1/todos", json={"title": "Buy milk"}).json()

    response = client.patch(f"/api/v1/todos/{created['id']}", json={"description": "x" * 2001})

    assert response.status_code == 422


def test_update_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.patch("/api/v1/todos/999999", json={"title": "whatever"})

    assert response.status_code == 404


def test_delete_removes_a_todo(client: TestClient) -> None:
    created = client.post("/api/v1/todos", json={"title": "Buy milk"}).json()

    delete_response = client.delete(f"/api/v1/todos/{created['id']}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/v1/todos/{created['id']}")
    assert get_response.status_code == 404


def test_delete_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.delete("/api/v1/todos/999999")

    assert response.status_code == 404


def test_openapi_schema_documents_the_todos_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/todos"]
    assert "post" in paths["/api/v1/todos"]
    assert "get" in paths["/api/v1/todos/{todo_id}"]
    assert "patch" in paths["/api/v1/todos/{todo_id}"]
    assert "delete" in paths["/api/v1/todos/{todo_id}"]
