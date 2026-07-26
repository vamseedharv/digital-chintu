"""Shopping list: create/list/update/delete/check-off. See
docs/features/020_Shopping_List.md.

"Check off" is a `PATCH` with `{"completed": true}` — same partial-update
shape `017_Reminders`/`018_Alarms`/`019_Todo`/`008_Settings` already
established. `quantity` is optional and clearable, same
"model_fields_set distinguishes omitted from explicit-null" approach
`019_Todo`'s `due_at` uses for the identical reason.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_shopping_list_service
from app.core.validation import validate_short_text
from app.domain.shopping import ShoppingItem
from app.services.shopping_list_service import ShoppingListService

router = APIRouter()

_MAX_NAME_LENGTH = 200
_MAX_QUANTITY_LENGTH = 50


class ShoppingItemResponse(BaseModel):
    id: int
    name: str
    quantity: str | None
    completed: bool
    created_at: datetime
    updated_at: datetime


class ShoppingItemListResponse(BaseModel):
    items: list[ShoppingItemResponse]


class ShoppingItemCreate(BaseModel):
    name: str
    quantity: str | None = None

    @field_validator("name")
    @classmethod
    def _valid_name(cls, value: str) -> str:
        return validate_short_text(value, "name", max_length=_MAX_NAME_LENGTH)


class ShoppingItemUpdate(BaseModel):
    """Partial update — omitted fields are left unchanged, same convention
    `TodoUpdate`/`ReminderUpdate` already use. `quantity` can also be
    explicitly *cleared* (`{"quantity": null}`) — see `_quantity_from_body`."""

    name: str | None = None
    quantity: str | None = None
    completed: bool | None = None

    @field_validator("name")
    @classmethod
    def _valid_name(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "name", max_length=_MAX_NAME_LENGTH)
            if value is not None
            else None
        )


def _quantity_from_body(body: ShoppingItemUpdate) -> tuple[str | None, bool]:
    provided = "quantity" in body.model_fields_set
    return body.quantity, provided


def _to_response(item: ShoppingItem) -> ShoppingItemResponse:
    return ShoppingItemResponse(
        id=item.id,
        name=item.name,
        quantity=item.quantity,
        completed=item.completed,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("/shopping-list", response_model=ShoppingItemListResponse)
def list_shopping_items(
    service: ShoppingListService = Depends(get_shopping_list_service),
) -> ShoppingItemListResponse:
    return ShoppingItemListResponse(items=[_to_response(i) for i in service.list_items()])


@router.post("/shopping-list", response_model=ShoppingItemResponse, status_code=201)
def create_shopping_item(
    body: ShoppingItemCreate,
    service: ShoppingListService = Depends(get_shopping_list_service),
) -> ShoppingItemResponse:
    try:
        item = service.create_item(name=body.name, quantity=body.quantity)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _to_response(item)


@router.get("/shopping-list/{item_id}", response_model=ShoppingItemResponse)
def get_shopping_item(
    item_id: int,
    service: ShoppingListService = Depends(get_shopping_list_service),
) -> ShoppingItemResponse:
    item = service.get_item(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"No shopping item found with id {item_id}")
    return _to_response(item)


@router.patch("/shopping-list/{item_id}", response_model=ShoppingItemResponse)
def update_shopping_item(
    item_id: int,
    body: ShoppingItemUpdate,
    service: ShoppingListService = Depends(get_shopping_list_service),
) -> ShoppingItemResponse:
    quantity, quantity_provided = _quantity_from_body(body)
    try:
        item = service.update_item(
            item_id,
            name=body.name,
            quantity=quantity,
            quantity_provided=quantity_provided,
            completed=body.completed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail=f"No shopping item found with id {item_id}")
    return _to_response(item)


@router.delete("/shopping-list/{item_id}", status_code=204, response_model=None)
def delete_shopping_item(
    item_id: int,
    service: ShoppingListService = Depends(get_shopping_list_service),
) -> None:
    if not service.delete_item(item_id):
        raise HTTPException(status_code=404, detail=f"No shopping item found with id {item_id}")
