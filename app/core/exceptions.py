"""Domain exceptions translated to HTTP errors at the router boundary."""
from __future__ import annotations


class APIKeyMissingError(Exception):
    pass


class APIKeyInvalidError(Exception):
    pass


class PermissionDeniedError(Exception):
    pass


class WorkspaceNotFoundError(Exception):
    pass


class UnsupportedInputTypeError(Exception):
    pass


class FileTooLargeError(Exception):
    pass
