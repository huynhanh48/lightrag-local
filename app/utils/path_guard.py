"""Path traversal & workspace-name validation (AGENTS.MD §11.7).

Workspace names are used to compose filesystem paths, so we must reject
anything that could escape the configured storage root.
"""
from __future__ import annotations

import os
import re

# Lowercase letters, digits, underscore. No dots, no slashes, no spaces.
_WORKSPACE_NAME_RE = re.compile(r"^[a-z0-9_]{1,64}$")


def validate_workspace_name(name: str) -> str:
    if not isinstance(name, str) or not _WORKSPACE_NAME_RE.match(name):
        raise ValueError(
            "Invalid workspace name. Use 1-64 chars of [a-z0-9_] only."
        )
    return name


def safe_join(root: str, *parts: str) -> str:
    """Join parts under `root`, refusing any traversal outside of it."""
    root_abs = os.path.abspath(root)
    candidate = os.path.abspath(os.path.join(root_abs, *parts))
    if not (candidate == root_abs or candidate.startswith(root_abs + os.sep)):
        raise ValueError("Path traversal detected.")
    return candidate
