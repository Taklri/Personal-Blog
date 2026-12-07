import httpx
import pytest
from fastapi import HTTPException

from backend.storage import Storage, detect_image_type


class Recorder:
    """Replaces httpx.post / httpx.delete and remembers each call."""

    def __init__(self, status_code=200):
        self.calls = []
        self.status_code = status_code

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return httpx.Response(self.status_code, request=httpx.Request("POST", url))


def test_detect_image_type():
    assert detect_image_type(b"\xff\xd8\xff rest") == ("jpg", "image/jpeg")
    assert detect_image_type(b"\x89PNG\r\n\x1a\n rest") == ("png", "image/png")
    assert detect_image_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == ("webp", "image/webp")
    assert detect_image_type(b"GIF89a") is None


def test_upload_calls_supabase_and_returns_public_url(monkeypatch):
    recorder = Recorder()
    monkeypatch.setattr(httpx, "post", recorder)
    storage = Storage("https://proj.supabase.co/", "sb_secret_abc", "covers")

    url = storage.upload(b"data", "png", "image/png")

    sent_url, kwargs = recorder.calls[0]
    name = sent_url.rsplit("/", 1)[1]
    assert sent_url == f"https://proj.supabase.co/storage/v1/object/covers/{name}"
    assert url == f"https://proj.supabase.co/storage/v1/object/public/covers/{name}"
    assert name.endswith(".png")
    assert kwargs["headers"] == {"apikey": "sb_secret_abc", "Content-Type": "image/png"}


def test_legacy_service_role_key_also_sends_bearer():
    storage = Storage("https://proj.supabase.co", "eyJhbGciOi.legacy.jwt", "covers")
    assert storage.headers["Authorization"] == "Bearer eyJhbGciOi.legacy.jwt"


def test_upload_failure_becomes_502(monkeypatch):
    monkeypatch.setattr(httpx, "post", Recorder(status_code=400))
    storage = Storage("https://proj.supabase.co", "sb_secret_abc", "covers")
    with pytest.raises(HTTPException) as error:
        storage.upload(b"data", "png", "image/png")
    assert error.value.status_code == 502


def test_delete_only_touches_own_bucket(monkeypatch):
    recorder = Recorder()
    monkeypatch.setattr(httpx, "delete", recorder)
    storage = Storage("https://proj.supabase.co", "sb_secret_abc", "covers")

    storage.delete("https://elsewhere.com/cat.png")
    storage.delete("https://proj.supabase.co/storage/v1/object/public/covers/abc.png")

    assert [url for url, _ in recorder.calls] == ["https://proj.supabase.co/storage/v1/object/covers/abc.png"]
