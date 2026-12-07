def create(client, admin_headers, title, categories, published=True):
    return client.post(
        "/posts",
        json={"title": title, "content": "x", "published": published, "categories": categories},
        headers=admin_headers,
    )


def category_slugs(post):
    return sorted(c["slug"] for c in post["categories"])


def test_list_categories(client):
    slugs = [c["slug"] for c in client.get("/categories").json()]
    assert slugs == ["achievements", "career", "personal"]


def test_create_post_with_several_categories(client, admin_headers):
    response = create(client, admin_headers, "Promoted", ["career", "achievements"])
    assert response.status_code == 201
    assert category_slugs(response.json()) == ["achievements", "career"]


def test_unknown_category_is_rejected(client, admin_headers):
    response = create(client, admin_headers, "Bad", ["cooking"])
    assert response.status_code == 422


def test_filter_posts_by_category(client, admin_headers):
    create(client, admin_headers, "Work news", ["career"])
    create(client, admin_headers, "Weekend", ["personal"])
    slugs = [p["slug"] for p in client.get("/posts?category=career").json()]
    assert slugs == ["work-news"]


def test_update_replaces_categories_only_when_sent(client, admin_headers):
    post = create(client, admin_headers, "T", ["career", "personal"]).json()

    kept = client.patch(f"/posts/{post['id']}", json={"title": "T2"}, headers=admin_headers).json()
    assert category_slugs(kept) == ["career", "personal"]

    replaced = client.patch(f"/posts/{post['id']}", json={"categories": ["achievements"]}, headers=admin_headers).json()
    assert category_slugs(replaced) == ["achievements"]


def test_delete_post_keeps_categories(client, admin_headers):
    post = create(client, admin_headers, "Bye", ["career"]).json()
    assert client.delete(f"/posts/{post['id']}", headers=admin_headers).status_code == 204
    assert len(client.get("/categories").json()) == 3
