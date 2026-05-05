"""Per-client permission model (AGENTS.MD §9).

MVP: in-memory map keyed by API key. For production you'd back this with a
database (the AGENTS.MD §7 `models/client.py` slot). The shape here matches
that future model so the router code won't change.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from app.core.config import Settings


@dataclass(frozen=True)
class ClientPermissions:
    api_key: str
    is_admin: bool
    can_query: bool = True
    can_upload: bool = False
    can_index: bool = False
    can_use_text: bool = True
    can_use_pdf: bool = True
    can_use_image: bool = False
    can_use_ocr: bool = False
    allowed_workspaces: frozenset[str] = field(default_factory=frozenset)
    allowed_models: frozenset[str] = field(default_factory=frozenset)


class PermissionRegistry:
    """Resolve API key -> ClientPermissions. Admin keys get full power."""

    def __init__(self, settings: Settings) -> None:
        admins: dict[str, ClientPermissions] = {
            key: ClientPermissions(
                api_key=key,
                is_admin=True,
                can_upload=True,
                can_index=True,
                can_use_image=True,
                can_use_ocr=True,
                allowed_workspaces=frozenset({"*"}),
                allowed_models=frozenset({"*"}),
            )
            for key in settings.admin_api_keys
        }
        # MVP: client keys get read-only, all-workspace access. Refine via DB later.
        clients: dict[str, ClientPermissions] = {
            key: ClientPermissions(
                api_key=key,
                is_admin=False,
                can_query=True,
                can_use_text=True,
                can_use_pdf=True,
                can_use_image=_env_bool("CLIENT_DEFAULT_IMAGE", False),
                can_use_ocr=_env_bool("CLIENT_DEFAULT_OCR", False),
                allowed_workspaces=frozenset({"*"}),
                allowed_models=frozenset({"*"}),
            )
            for key in settings.client_api_keys
        }
        self._by_key: dict[str, ClientPermissions] = {**admins, **clients}

    def get(self, api_key: str) -> ClientPermissions | None:
        return self._by_key.get(api_key)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def workspace_allowed(perms: ClientPermissions, workspace: str) -> bool:
    if "*" in perms.allowed_workspaces:
        return True
    return workspace in perms.allowed_workspaces


def model_allowed(perms: ClientPermissions, model: str) -> bool:
    if "*" in perms.allowed_models:
        return True
    return model in perms.allowed_models
