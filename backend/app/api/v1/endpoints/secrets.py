"""Generic secrets-management introspection (groundwork for Phase 5
integrations — see docs/architecture/06_SECURITY.md's "Secrets
management" section). Deliberately minimal and read-light: lists which
secret *names* are currently stored (never a value — see
app/services/secrets_service.py's own docstring) and allows revoking any
one of them by name. Every feature that actually needs to *set* a secret
(023_Weather's `PUT /api/v1/weather/api-key`) exposes its own friendly,
feature-scoped endpoint that calls `SecretsService` internally — this
router is an admin/debugging surface, not the primary write path, the
same "generic plumbing, bespoke per-feature UX" split
docs/architecture/06_SECURITY.md documents. There is deliberately no
generic `PUT`/`POST /api/v1/secrets` here for that reason.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.v1.deps import get_secrets_service
from app.services.secrets_service import SecretsService

router = APIRouter()


class SecretNamesResponse(BaseModel):
    names: list[str]


@router.get("/secrets", response_model=SecretNamesResponse)
def list_secrets(
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> SecretNamesResponse:
    return SecretNamesResponse(names=secrets_service.list_secret_names())


@router.delete("/secrets/{name}", status_code=204, response_model=None)
def delete_secret(
    name: str,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> None:
    # Deliberately idempotent — unlike app/api/v1/endpoints/context.py's
    # `DELETE /context/{key}` (404s on an unknown key), revoking a
    # credential that was never set isn't an error condition here: "make
    # sure this secret is gone" already holds either way.
    secrets_service.delete_secret(name)
