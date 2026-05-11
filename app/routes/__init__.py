"""Compose every resource router under a single root."""

from fastapi import APIRouter

from app.routes.admin import adminRouter
from app.routes.api_key import apiKeyRouter
from app.routes.chat import chatRouter
from app.routes.provider import providerRouter
from app.routes.rag_query import ragQueryRouter

RootRouter = APIRouter()
RootRouter.include_router(adminRouter)
RootRouter.include_router(apiKeyRouter)
RootRouter.include_router(chatRouter)
RootRouter.include_router(providerRouter)
RootRouter.include_router(ragQueryRouter)

__all__ = ["RootRouter"]
