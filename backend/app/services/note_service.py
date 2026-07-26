"""Business logic for notes (021_Notes): validates input before
persisting. See docs/features/021_Notes.md.

Deliberately simpler than app/services/reminder_service.py: no datetime
to validate/normalize, no notification/scheduler coupling — just a
short, optional title and a longer, required body.
"""

from app.core.validation import validate_short_text
from app.domain.notes import Note
from app.repositories.note_repository import NoteRepository

_MAX_TITLE_LENGTH = 200
_MAX_BODY_LENGTH = 10_000


class NoteService:
    def __init__(self, repository: NoteRepository) -> None:
        self._repository = repository

    def create_note(self, *, title: str | None, body: str) -> Note:
        validated_title = self._validate_title(title)
        validated_body = self._validate_body(body)
        return self._repository.create(title=validated_title, body=validated_body)

    def get_note(self, note_id: int) -> Note | None:
        return self._repository.get(note_id)

    def list_notes(self, *, query: str | None = None) -> list[Note]:
        return self._repository.get_all(query=query)

    def update_note(
        self,
        note_id: int,
        *,
        title: str | None = None,
        title_provided: bool = False,
        body: str | None = None,
    ) -> Note | None:
        # title=None with title_provided=True means "clear it" — only a
        # present, non-null value needs the length check below.
        validated_title = self._validate_title(title) if title is not None else None
        validated_body = self._validate_body(body) if body is not None else None
        return self._repository.update(
            note_id,
            title=validated_title,
            title_provided=title_provided,
            body=validated_body,
        )

    def delete_note(self, note_id: int) -> bool:
        return self._repository.delete(note_id)

    @staticmethod
    def _validate_title(title: str | None) -> str | None:
        if title is None:
            return None
        stripped = title.strip()
        if not stripped:
            return None
        if len(stripped) > _MAX_TITLE_LENGTH:
            raise ValueError(f"title must be {_MAX_TITLE_LENGTH} characters or fewer")
        return stripped

    @staticmethod
    def _validate_body(body: str) -> str:
        return validate_short_text(body, "body", max_length=_MAX_BODY_LENGTH)
