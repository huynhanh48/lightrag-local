"""Convenience entrypoint — `uvicorn main:app` mirrors `uvicorn app.main:app`."""
from app.main import app

__all__ = ["app"]
