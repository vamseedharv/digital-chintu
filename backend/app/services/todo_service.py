"""Business logic for todos (019_Todo): validates input before persisting.
See docs/features/019_Todo.md.

Deliberately simpler than app/services/reminder_service.py: `due_at` is
optional, purely informational (sorting/overdue display), and read by
nothing else — there is no `pop_due_*`/scheduler-facing method here, and
no NotificationSink dependency. See docs/features/019_Todo.md's
"Precondition check" for why that's an explicit decision, not a gap.
"""

from datetime import UTC, datetime

from app.core.validation import validate_short_text
from app.domain.todos import Todo
from app.repositories.todo_repository import TodoRepository

_MAX_TITLE_LENGTH = 200
_MAX_DESCRIPTION_LENGTH = 2000


class TodoService:
    def __init__(self, repository: TodoRepository) -> None:
        self._repository = repository

    def create_todo(
        self, *, title: str, description: str | None, due_at: datetime | None
    ) -> Todo:
        validated_title = validate_short_text(title, "title", max_length=_MAX_TITLE_LENGTH)
        validated_description = self._validate_description(description)
        validated_due_at = self._validate_due_at(due_at) if due_at is not None else None
        return self._repository.create(
            title=validated_title,
            description=validated_description,
            due_at=validated_due_at,
        )

    def get_todo(self, todo_id: int) -> Todo | None:
        return self._repository.get(todo_id)

    def list_todos(self) -> list[Todo]:
        return self._repository.get_all()

    def update_todo(
        self,
        todo_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        due_at: datetime | None = None,
        due_at_provided: bool = False,
        completed: bool | None = None,
    ) -> Todo | None:
        validated_title = (
            validate_short_text(title, "title", max_length=_MAX_TITLE_LENGTH)
            if title is not None
            else None
        )
        validated_description = (
            self._validate_description(description) if description is not None else None
        )
        # due_at=None with due_at_provided=True means "clear the due
        # date" (a real, intentional update) — only a *present, non-null*
        # value needs the timezone-aware check below.
        validated_due_at = self._validate_due_at(due_at) if due_at is not None else None
        return self._repository.update(
            todo_id,
            title=validated_title,
            description=validated_description,
            due_at=validated_due_at,
            due_at_provided=due_at_provided,
            completed=completed,
        )

    def delete_todo(self, todo_id: int) -> bool:
        return self._repository.delete(todo_id)

    @staticmethod
    def _validate_description(description: str | None) -> str | None:
        if description is None:
            return None
        stripped = description.strip()
        if len(stripped) > _MAX_DESCRIPTION_LENGTH:
            raise ValueError(f"description must be {_MAX_DESCRIPTION_LENGTH} characters or fewer")
        return stripped

    @staticmethod
    def _validate_due_at(due_at: datetime) -> datetime:
        """Requires a timezone-aware value and normalizes it to UTC —
        defense-in-depth alongside the API layer's own identical check
        (app/api/v1/endpoints/todos.py), same reasoning as
        ReminderService._validate_remind_at."""
        if due_at.tzinfo is None:
            raise ValueError(
                "due_at must include a timezone offset (e.g. end with 'Z' or '+00:00')"
            )
        return due_at.astimezone(UTC)
