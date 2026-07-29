"""Data access for the push_devices table — plain reads/writes/deletes,
no business rules (validation lives in
app/services/push_device_service.py, mirroring
context_memory_repository.py's own split for its own natural-key
table).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import PushDeviceModel
from app.domain.push_devices import PushDevice, PushPlatform


def _to_domain(model: PushDeviceModel) -> PushDevice:
    return PushDevice(
        push_token=model.push_token,
        platform=PushPlatform(model.platform),
        created_at=model.created_at,
    )


class PushDeviceRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def register(self, push_token: str, *, platform: PushPlatform) -> PushDevice:
        """Upserts by `push_token` — re-registering the same token (a
        rotated OS-issued value, or an app re-registering on every
        launch) updates `platform` in place rather than creating a
        duplicate row."""
        model = self._db.get(PushDeviceModel, push_token)
        if model is None:
            model = PushDeviceModel(push_token=push_token, platform=platform.value)
            self._db.add(model)
        else:
            model.platform = platform.value
        self._db.commit()
        return _to_domain(model)

    def unregister(self, push_token: str) -> bool:
        model = self._db.get(PushDeviceModel, push_token)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True

    def get_all(self) -> list[PushDevice]:
        rows = (
            self._db.execute(select(PushDeviceModel).order_by(PushDeviceModel.created_at))
            .scalars()
            .all()
        )
        return [_to_domain(row) for row in rows]
