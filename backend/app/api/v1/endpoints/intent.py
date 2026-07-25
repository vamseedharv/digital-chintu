"""Text-input fallback for intent routing (see docs/features/015_Intent_Router.md
for why this exists alongside the automatic STT-transcript path): lets a
caller route arbitrary text without needing real speech-to-text — this
repo's own integration tests use it for exactly that reason, and it's
available for a future typed-command UI to call directly, unchanged."""

from fastapi import APIRouter, Request
from pydantic import BaseModel, field_validator

from app.core.validation import validate_short_text
from app.domain.session_memory import DEFAULT_SESSION_ID
from app.services.intent_router_service import IntentRouterService

router = APIRouter()


class IntentRouteRequest(BaseModel):
    text: str
    # 016_Session_Memory: threads this call's turn into the same
    # short-term session a caller reuses across follow-up requests.
    # Defaults to the same session the voice/event-bus path always uses.
    session_id: str = DEFAULT_SESSION_ID

    @field_validator("text")
    @classmethod
    def _valid_text(cls, value: str) -> str:
        return validate_short_text(value, "text", max_length=500)

    @field_validator("session_id")
    @classmethod
    def _valid_session_id(cls, value: str) -> str:
        return validate_short_text(value, "session_id", max_length=128)


class IntentRouteResponse(BaseModel):
    recognized: bool
    intent: str | None
    response: str


class IntentStatusResponse(BaseModel):
    registered_intents: list[str]


@router.post("/intent/route", response_model=IntentRouteResponse)
def route_intent(body: IntentRouteRequest, request: Request) -> IntentRouteResponse:
    service: IntentRouterService = request.app.state.intent_router_service
    result = service.route(body.text, session_id=body.session_id)
    return IntentRouteResponse(
        recognized=result.recognized,
        intent=result.intent_name,
        response=result.response_text,
    )


@router.get("/intent/status", response_model=IntentStatusResponse)
def get_intent_status(request: Request) -> IntentStatusResponse:
    service: IntentRouterService = request.app.state.intent_router_service
    return IntentStatusResponse(registered_intents=service.registered_intent_names)
