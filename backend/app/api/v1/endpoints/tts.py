"""Text-to-speech: introspection plus the actual "any feature can call
this with a string and get audio out" service surface, exposed over HTTP.
See docs/features/013_Text_To_Speech.md."""

import asyncio

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, field_validator

from app.core.voice.tts_engine import TtsUnavailable
from app.core.voice.tts_runtime import TtsRuntime

router = APIRouter()

_MAX_TEXT_LENGTH = 1000


class TtsStatusResponse(BaseModel):
    enabled: bool
    available: bool
    voice: str | None
    reason: str | None


class SpeakRequest(BaseModel):
    text: str

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("text must not be blank")
        if len(stripped) > _MAX_TEXT_LENGTH:
            raise ValueError(f"text must be at most {_MAX_TEXT_LENGTH} characters")
        return stripped


@router.get("/tts/status", response_model=TtsStatusResponse)
def get_tts_status(request: Request) -> TtsStatusResponse:
    runtime: TtsRuntime = request.app.state.tts_runtime
    status = runtime.status
    return TtsStatusResponse(
        enabled=status.enabled,
        available=status.available,
        voice=status.voice,
        reason=status.reason,
    )


@router.post("/tts/speak")
async def speak(request: Request, body: SpeakRequest) -> Response:
    runtime: TtsRuntime = request.app.state.tts_runtime
    try:
        audio = await asyncio.to_thread(runtime.synthesize, body.text)
    except TtsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(content=audio, media_type="audio/wav")
