"""Business logic for durable context memory (033_Context_Memory):
validates facts before they're persisted and exposes a small, verb-based
API — remember/recall/forget — for both the intent router and any other
feature needing personalization. See docs/features/033_Context_Memory.md.

Data-minimization note (docs/architecture/06_SECURITY.md): `value`/`source`
are bounded (see the length constants below) — this store is for small,
explicit, named facts a caller deliberately decides are worth keeping long
-term, never a bulk copy of `016_Session_Memory`'s conversation history.
"""

from app.core.validation import validate_short_text
from app.domain.context_memory import ContextFact
from app.repositories.context_memory_repository import ContextMemoryRepository

_MAX_KEY_LENGTH = 128
_MAX_VALUE_LENGTH = 1000
_MAX_SOURCE_LENGTH = 64


class ContextMemoryService:
    def __init__(self, repository: ContextMemoryRepository) -> None:
        self._repository = repository

    def remember(self, key: str, value: str, *, source: str | None = None) -> ContextFact:
        validated_key = validate_short_text(key, "key", max_length=_MAX_KEY_LENGTH)
        validated_value = validate_short_text(value, "value", max_length=_MAX_VALUE_LENGTH)
        validated_source = (
            validate_short_text(source, "source", max_length=_MAX_SOURCE_LENGTH)
            if source is not None
            else None
        )
        return self._repository.set(validated_key, validated_value, source=validated_source)

    def recall(self, key: str) -> ContextFact | None:
        return self._repository.get(key)

    def recall_all(self) -> list[ContextFact]:
        return self._repository.get_all()

    def forget(self, key: str) -> bool:
        return self._repository.delete(key)

    def forget_all(self) -> int:
        return self._repository.clear_all()
