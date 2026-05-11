"""Domain exception hierarchy. Routes never raise these — services do."""

from app.exception.httpexception import (
    BadRequestException,
    ForbiddenException,
    HttpException,
    InternalServerErrorException,
    NotFoundException,
    UnauthorizedException,
)

__all__ = [
    "HttpException",
    "BadRequestException",
    "UnauthorizedException",
    "ForbiddenException",
    "NotFoundException",
    "InternalServerErrorException",
]
