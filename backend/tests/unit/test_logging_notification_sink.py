import logging

import pytest

from app.core.notifications.logging_sink import LoggingNotificationSink
from app.domain.notifications import Notification


@pytest.mark.asyncio
async def test_notify_logs_the_title_and_body(caplog: pytest.LogCaptureFixture) -> None:
    sink = LoggingNotificationSink()

    with caplog.at_level(logging.INFO):
        await sink.notify(Notification(title="Buy milk", body="2%"))

    assert "Buy milk" in caplog.text
    assert "2%" in caplog.text
