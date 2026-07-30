"""Aggregates all v1 API endpoint routers."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    alarms,
    auth,
    calendar,
    config,
    context,
    conversation,
    files,
    health,
    intent,
    media,
    news,
    notes,
    notifications,
    photos,
    plugins,
    reminders,
    search,
    secrets,
    settings,
    shopping,
    spotify,
    stt,
    todos,
    tts,
    users,
    wake_word,
    weather,
    youtube,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(config.router, tags=["config"])
api_router.include_router(plugins.router, tags=["plugins"])
api_router.include_router(settings.router, tags=["settings"])
api_router.include_router(wake_word.router, tags=["wake-word"])
api_router.include_router(stt.router, tags=["stt"])
api_router.include_router(tts.router, tags=["tts"])
api_router.include_router(conversation.router, tags=["conversation"])
api_router.include_router(intent.router, tags=["intent"])
api_router.include_router(context.router, tags=["context"])
api_router.include_router(search.router, tags=["search"])
api_router.include_router(reminders.router, tags=["reminders"])
api_router.include_router(alarms.router, tags=["alarms"])
api_router.include_router(todos.router, tags=["todos"])
api_router.include_router(shopping.router, tags=["shopping"])
api_router.include_router(notes.router, tags=["notes"])
api_router.include_router(calendar.router, tags=["calendar"])
api_router.include_router(secrets.router, tags=["secrets"])
api_router.include_router(weather.router, tags=["weather"])
api_router.include_router(news.router, tags=["news"])
api_router.include_router(spotify.router, tags=["spotify"])
api_router.include_router(youtube.router, tags=["youtube"])
api_router.include_router(photos.router, tags=["photos"])
api_router.include_router(files.router, tags=["files"])
api_router.include_router(media.router, tags=["media"])
api_router.include_router(notifications.router, tags=["notifications"])
api_router.include_router(admin.router, tags=["admin"])
api_router.include_router(auth.router, tags=["auth"])
api_router.include_router(users.router, tags=["users"])
