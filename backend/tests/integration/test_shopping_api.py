"""Integration tests for the shopping list (020_Shopping_List). See
docs/features/020_Shopping_List.md."""

from fastapi.testclient import TestClient


def test_create_returns_the_new_item(client: TestClient) -> None:
    response = client.post(
        "/api/v1/shopping-list", json={"name": "Milk", "quantity": "2 gallons"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Milk"
    assert body["quantity"] == "2 gallons"
    assert body["completed"] is False
    assert isinstance(body["id"], int)


def test_create_without_a_quantity_stores_null(client: TestClient) -> None:
    response = client.post("/api/v1/shopping-list", json={"name": "Milk"})

    assert response.status_code == 201
    assert response.json()["quantity"] is None


def test_create_rejects_a_blank_name(client: TestClient) -> None:
    response = client.post("/api/v1/shopping-list", json={"name": "   "})

    assert response.status_code == 422


def test_create_rejects_an_overly_long_name(client: TestClient) -> None:
    response = client.post("/api/v1/shopping-list", json={"name": "x" * 201})

    assert response.status_code == 422


def test_create_rejects_an_overly_long_quantity(client: TestClient) -> None:
    response = client.post(
        "/api/v1/shopping-list", json={"name": "Milk", "quantity": "x" * 51}
    )

    assert response.status_code == 422


def test_get_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.get("/api/v1/shopping-list/999999")

    assert response.status_code == 404


def test_get_returns_a_created_item(client: TestClient) -> None:
    created = client.post("/api/v1/shopping-list", json={"name": "Milk"}).json()

    response = client.get(f"/api/v1/shopping-list/{created['id']}")

    assert response.status_code == 200
    assert response.json()["name"] == "Milk"


def test_list_returns_every_created_item(client: TestClient) -> None:
    client.post("/api/v1/shopping-list", json={"name": "first"})
    client.post("/api/v1/shopping-list", json={"name": "second"})

    response = client.get("/api/v1/shopping-list")

    assert response.status_code == 200
    names = {i["name"] for i in response.json()["items"]}
    assert names == {"first", "second"}


def test_list_returns_an_empty_list_when_nothing_is_stored(client: TestClient) -> None:
    response = client.get("/api/v1/shopping-list")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_list_orders_unchecked_items_before_checked_ones(client: TestClient) -> None:
    first = client.post("/api/v1/shopping-list", json={"name": "Milk"}).json()
    client.post("/api/v1/shopping-list", json={"name": "Eggs"})
    client.patch(f"/api/v1/shopping-list/{first['id']}", json={"completed": True})

    response = client.get("/api/v1/shopping-list")

    names = [i["name"] for i in response.json()["items"]]
    assert names == ["Eggs", "Milk"]


def test_update_changes_only_the_provided_fields(client: TestClient) -> None:
    created = client.post(
        "/api/v1/shopping-list", json={"name": "Milk", "quantity": "2 gallons"}
    ).json()

    response = client.patch(f"/api/v1/shopping-list/{created['id']}", json={"name": "Oat milk"})

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Oat milk"
    assert body["quantity"] == "2 gallons"


def test_update_can_check_off_an_item(client: TestClient) -> None:
    created = client.post("/api/v1/shopping-list", json={"name": "Milk"}).json()

    response = client.patch(f"/api/v1/shopping-list/{created['id']}", json={"completed": True})

    assert response.status_code == 200
    assert response.json()["completed"] is True


def test_update_can_set_a_quantity(client: TestClient) -> None:
    created = client.post("/api/v1/shopping-list", json={"name": "Milk"}).json()
    assert created["quantity"] is None

    response = client.patch(
        f"/api/v1/shopping-list/{created['id']}", json={"quantity": "1 gallon"}
    )

    assert response.status_code == 200
    assert response.json()["quantity"] == "1 gallon"


def test_update_can_clear_a_quantity_by_sending_null(client: TestClient) -> None:
    created = client.post(
        "/api/v1/shopping-list", json={"name": "Milk", "quantity": "2 gallons"}
    ).json()
    assert created["quantity"] is not None

    response = client.patch(f"/api/v1/shopping-list/{created['id']}", json={"quantity": None})

    assert response.status_code == 200
    assert response.json()["quantity"] is None


def test_update_rejects_an_overly_long_quantity(client: TestClient) -> None:
    created = client.post("/api/v1/shopping-list", json={"name": "Milk"}).json()

    response = client.patch(
        f"/api/v1/shopping-list/{created['id']}", json={"quantity": "x" * 51}
    )

    assert response.status_code == 422


def test_update_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.patch("/api/v1/shopping-list/999999", json={"name": "whatever"})

    assert response.status_code == 404


def test_delete_removes_an_item(client: TestClient) -> None:
    created = client.post("/api/v1/shopping-list", json={"name": "Milk"}).json()

    delete_response = client.delete(f"/api/v1/shopping-list/{created['id']}")
    assert delete_response.status_code == 204

    get_response = client.get(f"/api/v1/shopping-list/{created['id']}")
    assert get_response.status_code == 404


def test_delete_returns_404_for_an_unknown_id(client: TestClient) -> None:
    response = client.delete("/api/v1/shopping-list/999999")

    assert response.status_code == 404


def test_openapi_schema_documents_the_shopping_list_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/shopping-list"]
    assert "post" in paths["/api/v1/shopping-list"]
    assert "get" in paths["/api/v1/shopping-list/{item_id}"]
    assert "patch" in paths["/api/v1/shopping-list/{item_id}"]
    assert "delete" in paths["/api/v1/shopping-list/{item_id}"]


def test_add_to_shopping_list_intent_creates_a_real_item_through_the_real_app(
    client: TestClient,
) -> None:
    """Proves the voice path end to end through the real app: routes a
    spoken-shaped utterance through the real, running intent router and
    confirms it created a real row, retrievable via the REST API — the
    same "prove the other input path through the real app" pattern
    015_Intent_Router's own test_intent_api.py established for
    who_are_you reflecting a real Settings PATCH."""
    response = client.post(
        "/api/v1/intent/route", json={"text": "add oat milk to the shopping list"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["recognized"] is True
    assert body["intent"] == "add_to_shopping_list"
    assert "oat milk" in body["response"]

    list_response = client.get("/api/v1/shopping-list")
    names = [i["name"] for i in list_response.json()["items"]]
    assert "oat milk" in names
