def create(client, admin_headers, title="Hello World!", published=True):
    return client.post(
        "/posts",
        json={"title": title, "content": "Some content", "published": published},
        headers=admin_headers,
    )


def test_create_post_requires_api_key(client):
    response = client.post("/posts", json={"title": "Hi", "content": "x"})
    assert response.status_code == 401


def test_create_post_generates_slug(client, admin_headers):
    response = create(client, admin_headers, title="Hello World!")
    assert response.status_code == 201
    assert response.json()["slug"] == "hello-world"


def test_duplicate_title_gets_number_suffix(client, admin_headers):
    create(client, admin_headers, title="Same Title")
    response = create(client, admin_headers, title="Same Title")
    assert response.json()["slug"] == "same-title-2"


def test_drafts_are_hidden_from_public(client, admin_headers):
    create(client, admin_headers, title="Secret Draft", published=False)

    public_slugs = [p["slug"] for p in client.get("/posts").json()]
    assert "secret-draft" not in public_slugs
    assert client.get("/posts/secret-draft").status_code == 404

    drafts = client.get("/posts/drafts", headers=admin_headers).json()
    assert [p["slug"] for p in drafts] == ["secret-draft"]


def test_get_missing_post_returns_404(client):
    assert client.get("/posts/does-not-exist").status_code == 404


def test_update_sets_updated_at_and_keeps_slug(client, admin_headers):
    post = create(client, admin_headers, title="Original").json()
    assert post["updated_at"] is None

    response = client.patch(f"/posts/{post['id']}", json={"title": "Renamed"}, headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Renamed"
    assert body["slug"] == "original"
    assert body["updated_at"] is not None


def test_delete_post(client, admin_headers):
    post = create(client, admin_headers).json()
    assert client.delete(f"/posts/{post['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"/posts/{post['slug']}").status_code == 404


def test_pagination_limits(client, admin_headers):
    for i in range(3):
        create(client, admin_headers, title=f"Post {i}")
    assert len(client.get("/posts?limit=2").json()) == 2
    assert client.get("/posts?limit=0").status_code == 422
    assert client.get("/posts?limit=500").status_code == 422
