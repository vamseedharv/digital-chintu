"""Durable, cross-session context memory (033_Context_Memory): user
preferences learned over time and recurring patterns, retrievable by the
intent router and other features needing personalization — see
docs/features/033_Context_Memory.md. Distinct from 016_Session_Memory's
in-process, per-restart-cleared conversation history; this persists via
the same SQLAlchemy/Alembic setup 008_Settings established.

Household-wide, same as Settings — no per-user scoping exists yet
(037_User_Profiles, unstarted); every client reads/writes the same facts.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_context_memory_service
from app.core.validation import validate_short_text
from app.domain.context_memory import ContextFact
from app.services.context_memory_service import ContextMemoryService

router = APIRouter()

_MAX_VALUE_LENGTH = 1000
_MAX_SOURCE_LENGTH = 64
_MAX_KEY_LENGTH = 128


class ContextFactResponse(BaseModel):
    key: str
    value: str
    source: str | None
    created_at: str
    updated_at: str


class ContextFactListResponse(BaseModel):
    facts: list[ContextFactResponse]


class ContextFactUpsert(BaseModel):
    value: str
    source: str | None = None

    @field_validator("value")
    @classmethod
    def _valid_value(cls, value: str) -> str:
        return validate_short_text(value, "value", max_length=_MAX_VALUE_LENGTH)

    @field_validator("source")
    @classmethod
    def _valid_source(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "source", max_length=_MAX_SOURCE_LENGTH)
            if value is not None
            else None
        )


class ContextClearResponse(BaseModel):
    deleted_count: int


def _validated_key(key: str) -> str:
    # A path parameter isn't validated by a Pydantic model the way a
    # request body's fields are, so a raised ValueError here would
    # otherwise surface as an unhandled 500 — convert it to the same 422
    # a body-field validator produces.
    try:
        return validate_short_text(key, "key", max_length=_MAX_KEY_LENGTH)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_response(fact: ContextFact) -> ContextFactResponse:
    return ContextFactResponse(
        key=fact.key,
        value=fact.value,
        source=fact.source,
        created_at=fact.created_at.isoformat(),
        updated_at=fact.updated_at.isoformat(),
    )


@router.get("/context", response_model=ContextFactListResponse)
def list_context_facts(
    service: ContextMemoryService = Depends(get_context_memory_service),
) -> ContextFactListResponse:
    return ContextFactListResponse(facts=[_to_response(fact) for fact in service.recall_all()])


@router.get("/context/{key}", response_model=ContextFactResponse)
def get_context_fact(
    key: str,
    service: ContextMemoryService = Depends(get_context_memory_service),
) -> ContextFactResponse:
    validated_key = _validated_key(key)
    fact = service.recall(validated_key)
    if fact is None:
        raise HTTPException(
            status_code=404, detail=f"No context fact stored for key '{validated_key}'"
        )
    return _to_response(fact)


@router.put("/context/{key}", response_model=ContextFactResponse)
def upsert_context_fact(
    key: str,
    body: ContextFactUpsert,
    service: ContextMemoryService = Depends(get_context_memory_service),
) -> ContextFactResponse:
    validated_key = _validated_key(key)
    fact = service.remember(validated_key, body.value, source=body.source)
    return _to_response(fact)


@router.delete("/context/{key}", status_code=204, response_model=None)
def delete_context_fact(
    key: str,
    service: ContextMemoryService = Depends(get_context_memory_service),
) -> None:
    validated_key = _validated_key(key)
    if not service.forget(validated_key):
        raise HTTPException(
            status_code=404, detail=f"No context fact stored for key '{validated_key}'"
        )


@router.delete("/context", response_model=ContextClearResponse)
def clear_context_facts(
    service: ContextMemoryService = Depends(get_context_memory_service),
) -> ContextClearResponse:
    return ContextClearResponse(deleted_count=service.forget_all())
