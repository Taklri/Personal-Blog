import pytest

from backend.config import settings
from backend.main import app
from backend.storage import get_optional_storage

PNG = b"\x89PNG\r\n\x1a\n" + b"fake image body"
JPEG = b"\xff\xd8\xff" + b"fake image body"


class FakeStorage:
    """Stands in for Supabase Storage so tests never upload real files."""

    def __init__(self):
        self.uploaded = []
        self.deleted = []

    def upload(self, data, extension, content_type):
        url = f"https://storage.test/covers/{len(self.uploaded) + 1}.{extension}"
        self.uploaded.append((url, content_type))
        return url

    def delete(self, public_url):
        self.deleted.append(public_url)


@pytest.fixture
def storage(client):
    fake = FakeStorage()
    app.dependency_overrides[get_optional_storage] = lambda: fake
    return fake


@pytest.fixture
def post(client, admin_headers):
    return client.post("/posts", json={"title": "Hello", "content": "x", "published": True}, headers=admin_headers).json()


def upload(client, admin_headers, post_id, data, filename="cover.png"):
    return client.put(f"/posts/{post_id}/cover", files={"file": (filename, data)}, headers=admin_headers)


def test_post_has_share_url_and_no_cover(post):
    assert post["share_url"] == f"{settings.site_url}/posts/hello"
    assert post["cover_image_url"] is None


def test_upload_cover_sets_url(client, admin_headers, storage, post):
    response = upload(client, admin_headers, post["id"], PNG)
    assert response.status_code == 200
    assert response.json()["cover_image_url"] == "https://storage.test/covers/1.png"
    assert storage.uploaded == [("https://storage.test/covers/1.png", "image/png")]
    assert client.get("/posts/hello").json()["cover_image_url"] == "https://storage.test/covers/1.png"


def test_replacing_cover_deletes_old_file(client, admin_headers, storage, post):
    upload(client, admin_headers, post["id"], PNG)
    response = upload(client, admin_headers, post["id"], JPEG, "new.jpg")
    assert response.json()["cover_image_url"] == "https://storage.test/covers/2.jpg"
    assert storage.deleted == ["https://storage.test/covers/1.png"]


def test_upload_requires_api_key(client, storage, post):
    response = client.put(f"/posts/{post['id']}/cover", files={"file": ("c.png", PNG)})
    assert response.status_code == 401


def test_upload_rejects_non_images(client, admin_headers, storage, post):
    response = upload(client, admin_headers, post["id"], b"%PDF-1.7 not an image", "cover.png")
    assert response.status_code == 415
    assert storage.uploaded == []


def test_upload_rejects_large_files(client, admin_headers, storage, post, monkeypatch):
    monkeypatch.setattr(settings, "max_cover_bytes", 10)
    response = upload(client, admin_headers, post["id"], PNG)
    assert response.status_code == 413


def test_upload_to_missing_post_is_404(client, admin_headers, storage):
    assert upload(client, admin_headers, 999, PNG).status_code == 404


def test_upload_without_storage_config_is_503(client, admin_headers, post):
    app.dependency_overrides[get_optional_storage] = lambda: None
    assert upload(client, admin_headers, post["id"], PNG).status_code == 503


def test_remove_cover(client, admin_headers, storage, post):
    upload(client, admin_headers, post["id"], PNG)
    response = client.delete(f"/posts/{post['id']}/cover", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["cover_image_url"] is None
    assert storage.deleted == ["https://storage.test/covers/1.png"]


def test_deleting_post_deletes_its_cover(client, admin_headers, storage, post):
    upload(client, admin_headers, post["id"], PNG)
    assert client.delete(f"/posts/{post['id']}", headers=admin_headers).status_code == 204
    assert storage.deleted == ["https://storage.test/covers/1.png"]
