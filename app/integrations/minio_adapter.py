"""MinIO object-storage adapter.

Wraps the `minio` SDK behind a project-shaped interface so services don't
import a third-party client directly. One singleton lives in the
composition root (`app.services.container`) and is injected via
`Depends(get_minio_adapter)`.

The adapter is responsible for object-key shape — callers pass workspace
name + original filename, the adapter computes the safe key.
"""

from __future__ import annotations

import io
import logging
import re
import uuid
from datetime import timedelta

from minio import Minio
from minio.error import S3Error

logger = logging.getLogger(__name__)

_UNSAFE_NAME_CHARS = re.compile(r"[^A-Za-z0-9._-]")


def _sanitize_filename(name: str | None) -> str:
    """Strip path traversal and non-portable chars; fall back to 'upload.bin'."""
    if not name:
        return "upload.bin"
    base = name.replace("\\", "/").rsplit("/", 1)[-1].strip()
    base = _UNSAFE_NAME_CHARS.sub("_", base)
    return base or "upload.bin"


class MinIOAdapter:
    def __init__(
        self,
        *,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        secure: bool = False,
        region: str | None = None,
    ) -> None:
        self._bucket = bucket
        self._client = Minio(
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure,
            region=region,
        )

    def ensure_bucket(self) -> None:
        """Create the bucket if missing. Safe to call repeatedly."""
        try:
            if not self._client.bucket_exists(self._bucket):
                self._client.make_bucket(self._bucket)
                logger.info("Created MinIO bucket %s", self._bucket)
        except S3Error as exc:
            raise RuntimeError(
                f"MinIO bucket {self._bucket!r} unreachable: {exc}"
            ) from exc

    @property
    def bucket(self) -> str:
        return self._bucket

    @staticmethod
    def build_object_key(workspace: str, filename: str | None) -> str:
        """Build a per-workspace object key: `<workspace>/<uuid>/<safe-name>`."""
        safe_name = _sanitize_filename(filename)
        return f"{workspace}/{uuid.uuid4().hex}/{safe_name}"

    def put_bytes(
        self,
        object_key: str,
        payload: bytes,
        *,
        content_type: str | None = None,
    ) -> str:
        data = io.BytesIO(payload)
        self._client.put_object(
            bucket_name=self._bucket,
            object_name=object_key,
            data=data,
            length=len(payload),
            content_type=content_type or "application/octet-stream",
        )
        return object_key

    def delete(self, object_key: str) -> None:
        try:
            self._client.remove_object(self._bucket, object_key)
        except S3Error as exc:
            logger.warning("MinIO delete failed for %s: %s", object_key, exc)

    def presigned_get_url(self, object_key: str, expires_seconds: int = 3600) -> str:
        return self._client.presigned_get_object(
            self._bucket, object_key, expires=timedelta(seconds=expires_seconds)
        )
