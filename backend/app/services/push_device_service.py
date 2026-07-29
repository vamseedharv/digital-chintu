"""Business logic for the mobile push-device registry (038_Mobile_API):
validates a push token before it's persisted. See
app/domain/push_devices.py's own docstring for why this is a registry
only — no actual push delivery happens anywhere in this app yet.
"""

from app.core.validation import validate_short_text
from app.domain.push_devices import PushDevice, PushPlatform
from app.repositories.push_device_repository import PushDeviceRepository

_MAX_PUSH_TOKEN_LENGTH = 500


class PushDeviceService:
    def __init__(self, repository: PushDeviceRepository) -> None:
        self._repository = repository

    def register(self, push_token: str, *, platform: PushPlatform) -> PushDevice:
        validated_token = validate_short_text(
            push_token, "push_token", max_length=_MAX_PUSH_TOKEN_LENGTH
        )
        return self._repository.register(validated_token, platform=platform)

    def unregister(self, push_token: str) -> bool:
        return self._repository.unregister(push_token)

    def list_devices(self) -> list[PushDevice]:
        return self._repository.get_all()
