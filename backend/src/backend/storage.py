"""Talks to Supabase Storage so routes can upload and delete cover images."""

import logging
import uuid

import httpx
from fastapi import Depends, HTTPException

from backend.config import settings

logger = logging.getLogger(__name__)

# The first bytes of each allowed image format. Checking the file itself is safer
# than trusting the Content-Type the client claims.
IMAGE_SIGNATURES = {
    "jpg": (b"\xff\xd8\xff", "image/jpeg"),
    "png": (b"\x89PNG\r\n\x1a\n", "image/png"),
}


def detect_image_type(data: bytes) -> tuple[str, str] | None:
    """Return (extension, content type) for a JPEG, PNG or WebP file, else None."""
    for extension, (signature, content_type) in IMAGE_SIGNATURES.items():
        if data.startswith(signature):
            return extension, content_type
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


class Storage:
    def __init__(self, base_url: str, secret_key: str, bucket: str):
        self.base_url = base_url.rstrip("/")
        self.bucket = bucket
        # New "sb_secret_..." keys go in the apikey header only; legacy
        # service_role keys are JWTs and also go in Authorization.
        self.headers = {"apikey": secret_key}
        if not secret_key.startswith("sb_"):
            self.headers["Authorization"] = f"Bearer {secret_key}"

    def _object_url(self, path: str) -> str:
        return f"{self.base_url}/storage/v1/object/{self.bucket}/{path}"

    def public_url(self, path: str) -> str:
        return f"{self.base_url}/storage/v1/object/public/{self.bucket}/{path}"

    def upload(self, data: bytes, extension: str, content_type: str) -> str:
        """Upload an image under a random name and return its public URL."""
        path = f"{uuid.uuid4().hex}.{extension}"
        try:
            response = httpx.post(
                self._object_url(path),
                content=data,
                headers={**self.headers, "Content-Type": content_type},
                timeout=30,
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            logger.error("Cover upload to Supabase Storage failed: %s", error)
            raise HTTPException(status_code=502, detail="Could not upload the image to storage")
        return self.public_url(path)

    def delete(self, public_url: str) -> None:
        """Delete a file this bucket served. Failures are only logged: a leftover file is harmless."""
        prefix = self.public_url("")
        if not public_url.startswith(prefix):
            return
        try:
            response = httpx.delete(self._object_url(public_url.removeprefix(prefix)), headers=self.headers, timeout=30)
            response.raise_for_status()
        except httpx.HTTPError as error:
            logger.warning("Could not delete old cover %s: %s", public_url, error)


def get_optional_storage() -> Storage | None:
    """Storage if SUPABASE_URL and SUPABASE_SECRET_KEY are set, else None."""
    if not settings.supabase_url or not settings.supabase_secret_key:
        return None
    return Storage(settings.supabase_url, settings.supabase_secret_key, settings.storage_bucket)


def get_storage(storage: Storage | None = Depends(get_optional_storage)) -> Storage:
    """For routes that cannot work without storage, such as uploading."""
    if storage is None:
        raise HTTPException(status_code=503, detail="Image storage is not configured")
    return storage
