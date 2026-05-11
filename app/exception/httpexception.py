"""Domain exceptions translated to JSON errors by the global handler in main.py.

Services raise these instead of fastapi.HTTPException, so the router layer
stays free of HTTP-status decisions and the response shape is uniform.
"""

from __future__ import annotations

from fastapi import status


class HttpException(Exception):
    """Base for every domain exception that should surface as a JSON error."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR

    def __init__(self, message: str = "Internal server error") -> None:
        self.message = message
        super().__init__(message)


class BadRequestException(HttpException):
    status_code = status.HTTP_400_BAD_REQUEST

    def __init__(self, message: str = "Bad request") -> None:
        super().__init__(message)


class UnauthorizedException(HttpException):
    status_code = status.HTTP_401_UNAUTHORIZED

    def __init__(self, message: str = "Unauthorized") -> None:
        super().__init__(message)


class ForbiddenException(HttpException):
    status_code = status.HTTP_403_FORBIDDEN

    def __init__(self, message: str = "Forbidden") -> None:
        super().__init__(message)


class NotFoundException(HttpException):
    status_code = status.HTTP_404_NOT_FOUND

    def __init__(self, message: str = "Not found") -> None:
        super().__init__(message)


class InternalServerErrorException(HttpException):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR

    def __init__(self, message: str = "Internal server error") -> None:
        super().__init__(message)
