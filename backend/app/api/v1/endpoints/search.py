"""Web search (034_Search): a status endpoint plus the actual search
call, exposed over HTTP for the dashboard search widget (and any other
future caller) — see docs/features/034_Search.md. Mirrors
`tts.py`'s status+action split and its `TtsUnavailable` -> `503` pattern.
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, field_validator

from app.core.validation import validate_short_text
from app.domain.search import SearchResult
from app.services.search_service import SearchService, SearchUnavailable

router = APIRouter()

_MAX_QUERY_LENGTH = 200


class SearchStatusResponse(BaseModel):
    available: bool


class SearchRequest(BaseModel):
    query: str

    @field_validator("query")
    @classmethod
    def _valid_query(cls, value: str) -> str:
        return validate_short_text(value, "query", max_length=_MAX_QUERY_LENGTH)


class SearchResultResponse(BaseModel):
    title: str
    url: str
    snippet: str


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResultResponse]


def _to_response(result: SearchResult) -> SearchResultResponse:
    return SearchResultResponse(title=result.title, url=result.url, snippet=result.snippet)


@router.get("/search/status", response_model=SearchStatusResponse)
def get_search_status(request: Request) -> SearchStatusResponse:
    service: SearchService = request.app.state.search_service
    return SearchStatusResponse(available=service.available)


@router.post("/search", response_model=SearchResponse)
def search(body: SearchRequest, request: Request) -> SearchResponse:
    service: SearchService = request.app.state.search_service
    try:
        results = service.search(body.query)
    except SearchUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return SearchResponse(query=body.query, results=[_to_response(r) for r in results])
