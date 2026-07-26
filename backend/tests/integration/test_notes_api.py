"""Integration tests for notes (021_Notes). See docs/features/021_Notes.md."""

from fastapi.testclient import TestClient


def test_create_returns_the_new_note(client: TestClient) -> None:
    response = client.post(
        "/api/v1/notes", json={"title": "Groceries", "body": "Milk, eggs, bread"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Groceries"
    assert body["body"] == "Milk, eggs, bread"
    assert isinstance(body["id"], int)


def test_create_without_a_title_stores_null(client: TestClient) -> None:
    response = client.post("/api/v1/notes", json={"body": "stuff"})

    assert response.status_code == 201
    assert response.json()["title"] is None


def test_create_rejects_a_blank_body(client: TestClient) -> None:
    response = client.post("/api/v1/notes", json={"body": "   "})

    assert response.status_code == 422


def test_create_rejects_an_overly_long_title(client: TestClient) -> None:
    response = client.post("/api/v1/notes", json={"title": "x" * 201, "body": "stuff"})

    assert response.status_code == 422


def test_create_rejects_an_overly_long_body(client: TestClient) -> None:
    response = client.post("/api/v1/notes", json={"body": "x" * 10_001})

    assert response.status_code == 422


def test_create_requires_a_body(client: TestClient) -> None:
    response = client.post("/api/v1/notes", json={"title": "Groceries"})

    assert response.status_code == 422


def test_get_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.get("/api/v1/notes/999999")

    assert response.status_code == 404


def test_get_returns_a_created_note(client: TestClient) -> None:
    created = client.post("/api/v1/notes", json={"body": "stuff"}).json()

    response = client.get(f"/api/v1/notes/{created['id']}")

    assert response.status_code == 200
    assert response.json()["body"] == "stuff"


def test_list_returns_every_created_note(client: TestClient) -> None:
    client.post("/api/v1/notes", json={"title": "first", "body": "a"})
    client.post("/api/v1/notes", json={"title": "second", "body": "b"})

    response = client.get("/api/v1/notes")

    assert response.status_code == 200
    titles = {n["title"] for n in response.json()["notes"]}
    assert titles == {"first", "second"}


def test_list_returns_an_empty_list_when_nothing_is_stored(client: TestClient) -> None:
    response = client.get("/api/v1/notes")

    assert response.status_code == 200
    assert response.json() == {"notes": []}


def test_list_orders_by_most_recently_updated_first(client: TestClient) -> None:
    first = client.post("/api/v1/notes", json={"title": "first", "body": "a"}).json()
    client.post("/api/v1/notes", json={"title": "second", "body": "b"})
    client.patch(f"/api/v1/notes/{first['id']}", json={"body": "a, edited"})

    response = client.get("/api/v1/notes")

    titles = [n["title"] for n in response.json()["notes"]]
    assert titles == ["first", "second"]


class TestSearchFilter:
    def test_q_filters_by_title_or_body(self, client: TestClient) -> None:
        client.post("/api/v1/notes", json={"title": "Grocery list", "body": "milk and eggs"})
        client.post("/api/v1/notes", json={"title": "Meeting notes", "body": "discussed roadmap"})

        response = client.get("/api/v1/notes", params={"q": "roadmap"})

        titles = [n["title"] for n in response.json()["notes"]]
        assert titles == ["Meeting notes"]

    def test_q_is_case_insensitive(self, client: TestClient) -> None:
        client.post("/api/v1/notes", json={"title": "Grocery List", "body": "milk"})

        response = client.get("/api/v1/notes", params={"q": "GROCERY"})

        assert len(response.json()["notes"]) == 1

    def test_no_q_returns_every_note(self, client: TestClient) -> None:
        client.post("/api/v1/notes", json={"title": "a", "body": "a"})
        client.post("/api/v1/notes", json={"title": "b", "body": "b"})

        response = client.get("/api/v1/notes")

        assert len(response.json()["notes"]) == 2

    def test_q_with_no_match_returns_an_empty_list(self, client: TestClient) -> None:
        client.post("/api/v1/notes", json={"title": "Grocery list", "body": "milk"})

        response = client.get("/api/v1/notes", params={"q": "asdkfjhaslkdjfh"})

        assert response.json() == {"notes": []}


def test_update_changes_only_the_provided_fields(client: TestClient) -> None:
    created = client.post("/api/v1/notes", json={"title": "Groceries", "body": "Milk"}).json()

    response = client.patch(f"/api/v1/notes/{created['id']}", json={"body": "Milk, eggs"})

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Groceries"
    assert body["body"] == "Milk, eggs"


def test_update_can_set_a_title(client: TestClient) -> None:
    created = client.post("/api/v1/notes", json={"body": "stuff"}).json()
    assert created["title"] is None

    response = client.patch(f"/api/v1/notes/{created['id']}", json={"title": "Now titled"})

    assert response.status_code == 200
    assert response.json()["title"] == "Now titled"


def test_update_can_clear_a_title_by_sending_null(client: TestClient) -> None:
    created = client.post("/api/v1/notes", json={"title": "Groceries", "body": "Milk"}).json()
    assert created["title"] is not None

    response = client.patch(f"/api/v1/notes/{created['id']}", json={"title": None})

    assert response.status_code == 200
    assert response.json()["title"] is None


def test_update_rejects_a_blank_body(client: TestClient) -> None:
    created = client.post("/api/v1/notes", json={"body": "stuff"}).json()

    response = client.patch(f"/api/v1/notes/{created['id']}", json={"body": "   "})

    assert response.status_code == 422


def test_update_rejects_an_overly_long_body(client: TestClient) -> None:
    created = client.post("/api/v1/notes", json={"body": "stuff"}).json()

    response = client.patch(f"/api/v1/notes/{created['id']}", json={"body": "x" * 10_001})

    assert response.status_code == 422


def test_update_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.patch("/api/v1/notes/999999", json={"body": "whatever"})

    assert response.status_code == 404


def test_delete_removes_a_note(client: TestClient) -> None:
    created = client.post("/api/v1/notes", json={"body": "stuff"}).json()

    delete_response = client.delete(f"/api/v1/notes/{created['id']}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/v1/notes/{created['id']}")
    assert get_response.status_code == 404


def test_delete_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.delete("/api/v1/notes/999999")

    assert response.status_code == 404


def test_openapi_schema_documents_the_notes_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/notes"]
    assert "post" in paths["/api/v1/notes"]
    assert "get" in paths["/api/v1/notes/{note_id}"]
    assert "patch" in paths["/api/v1/notes/{note_id}"]
    assert "delete" in paths["/api/v1/notes/{note_id}"]
