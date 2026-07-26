"""Dashboard headline feed (024_News): a status endpoint plus the
headline fetch itself, exposed over HTTP for the dashboard's News widget.
Mirrors calendar.py's status+action split and its
`CalendarUnavailable` -> `503` pattern. See docs/features/024_News.md.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.api.v1.deps import get_settings_service
from app.domain.news import NewsHeadline
from app.services.news_service import NewsService, NewsUnavailable
from app.services.settings_service import SettingsService

router = APIRouter()


class NewsStatusResponse(BaseModel):
    available: bool


class NewsHeadlineResponse(BaseModel):
    title: str
    link: str
    published_at: datetime | None
    source: str | None
    summary: str | None


class NewsHeadlineListResponse(BaseModel):
    headlines: list[NewsHeadlineResponse]


def _to_response(headline: NewsHeadline) -> NewsHeadlineResponse:
    return NewsHeadlineResponse(
        title=headline.title,
        link=headline.link,
        published_at=headline.published_at,
        source=headline.source,
        summary=headline.summary,
    )


@router.get("/news/status", response_model=NewsStatusResponse)
def get_news_status(
    settings_service: SettingsService = Depends(get_settings_service),
) -> NewsStatusResponse:
    """Whether a feed URL is *configured* — not a live fetch (mirrors
    calendar.py's/search.py's own status endpoints)."""
    effective = settings_service.get_effective_settings()
    return NewsStatusResponse(available=bool(effective.news_feed_url))


@router.get("/news/headlines", response_model=NewsHeadlineListResponse)
def get_news_headlines(
    request: Request,
    settings_service: SettingsService = Depends(get_settings_service),
) -> NewsHeadlineListResponse:
    effective = settings_service.get_effective_settings()
    news_service: NewsService = request.app.state.news_service
    try:
        headlines = news_service.get_headlines(effective.news_feed_url)
    except NewsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return NewsHeadlineListResponse(headlines=[_to_response(h) for h in headlines])
