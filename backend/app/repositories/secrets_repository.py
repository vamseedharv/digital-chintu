"""Data access for the secrets table — plain reads/writes/deletes of
already-encrypted ciphertext, no business rules and no encryption/
decryption of its own (that's app/services/secrets_service.py's job,
mirroring settings_repository.py's/context_memory_repository.py's own
split). This repository never sees a plaintext secret value."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import SecretModel


class SecretsRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get(self, name: str) -> str | None:
        model = self._db.get(SecretModel, name)
        return model.ciphertext if model is not None else None

    def set(self, name: str, ciphertext: str) -> None:
        model = self._db.get(SecretModel, name)
        if model is None:
            self._db.add(SecretModel(name=name, ciphertext=ciphertext))
        else:
            model.ciphertext = ciphertext
        self._db.commit()

    def delete(self, name: str) -> bool:
        model = self._db.get(SecretModel, name)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True

    def list_names(self) -> list[str]:
        rows = self._db.execute(select(SecretModel.name).order_by(SecretModel.name)).scalars().all()
        return list(rows)
