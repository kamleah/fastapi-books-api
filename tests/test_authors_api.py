"""Tests for /api/v1/authors."""


def test_create_and_get_author(client):
    created = client.post("/api/v1/authors", json={"name": "Grace Hopper", "email": "grace@example.com"})
    assert created.status_code == 201

    fetched = client.get(f"/api/v1/authors/{created.json()['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["email"] == "grace@example.com"


def test_duplicate_email_returns_409(client, author):
    response = client.post("/api/v1/authors", json={"name": "Someone Else", "email": author["email"]})
    assert response.status_code == 409


def test_invalid_email_returns_422(client):
    assert client.post("/api/v1/authors", json={"name": "X", "email": "not-an-email"}).status_code == 422


def test_list_authors_is_paginated(client):
    for i in range(12):
        client.post("/api/v1/authors", json={"name": f"Author {i}", "email": f"a{i}@example.com"})
    page = client.get("/api/v1/authors", params={"page": 2, "page_size": 5}).json()
    assert page["total"] == 12
    assert page["total_pages"] == 3
    assert len(page["items"]) == 5


def test_cannot_delete_author_with_books(client, author, make_book):
    make_book()
    assert client.delete(f"/api/v1/authors/{author['id']}").status_code == 409


def test_delete_author_without_books(client, author):
    assert client.delete(f"/api/v1/authors/{author['id']}").status_code == 204
    assert client.get(f"/api/v1/authors/{author['id']}").status_code == 404
