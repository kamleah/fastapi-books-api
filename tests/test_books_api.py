"""End-to-end tests for /api/v1/books (router -> service -> repository -> database)."""
from sqlalchemy import select

from app.models.outbox_event import OutboxEvent


def test_create_book_saves_description_and_outbox_event(client, db, make_book):
    response = make_book(title="Clean Code", description="A handbook of agile craftsmanship")
    assert response.status_code == 201
    body = response.json()
    assert body["description"] == "A handbook of agile craftsmanship"

    # The same transaction wrote an outbox event carrying the description (used by semantic search).
    event = db.scalars(select(OutboxEvent)).one()
    assert event.event_type == "book_created"
    assert event.aggregate_id == body["id"]
    assert event.payload["description"] == "A handbook of agile craftsmanship"
    assert event.processed_at is None


def test_duplicate_isbn_is_rejected(make_book):
    assert make_book(isbn="9781234567890").status_code == 201
    response = make_book(isbn="9781234567890")
    assert response.status_code == 409
    assert "ISBN" in response.json()["detail"]


def test_unknown_author_is_rejected(make_book):
    response = make_book(author_id=9999)
    assert response.status_code == 409


def test_validation_errors_return_422(make_book):
    assert make_book(price="-5").status_code == 422
    assert make_book(isbn="123").status_code == 422


def test_list_pagination_and_totals(client, make_book):
    for _ in range(25):
        assert make_book().status_code == 201

    page3 = client.get("/api/v1/books", params={"page": 3, "page_size": 10}).json()
    assert page3["total"] == 25
    assert page3["total_pages"] == 3
    assert len(page3["items"]) == 5


def test_search_filter_and_sort(client, make_book):
    make_book(title="Python Basics", price="30.00")
    make_book(title="Advanced Python", price="50.00")
    make_book(title="Cooking", price="20.00")

    found = client.get("/api/v1/books", params={"search": "python"}).json()
    assert found["total"] == 2

    priced = client.get("/api/v1/books", params={"min_price": 25, "max_price": 40}).json()
    assert [b["title"] for b in priced["items"]] == ["Python Basics"]

    cheapest_last = client.get("/api/v1/books", params={"sort_by": "price", "order": "desc"}).json()
    assert [b["title"] for b in cheapest_last["items"]] == ["Advanced Python", "Python Basics", "Cooking"]


def test_invalid_price_range_returns_400(client):
    response = client.get("/api/v1/books", params={"min_price": 50, "max_price": 10})
    assert response.status_code == 400


def test_invalid_sort_column_returns_422(client):
    assert client.get("/api/v1/books", params={"sort_by": "password"}).status_code == 422


def test_patch_updates_only_sent_fields(client, db, make_book):
    book = make_book(title="Old", price="10.00").json()

    response = client.patch(f"/api/v1/books/{book['id']}", json={"title": "New"})
    assert response.status_code == 200
    assert response.json()["title"] == "New"
    assert response.json()["price"] == "10.00"  # untouched

    events = [e.event_type for e in db.scalars(select(OutboxEvent).order_by(OutboxEvent.id))]
    assert events == ["book_created", "book_updated"]


def test_patch_unknown_book_returns_404(client):
    assert client.patch("/api/v1/books/12345", json={"title": "x"}).status_code == 404


def test_delete_book_records_outbox_event(client, db, make_book):
    book = make_book().json()

    assert client.delete(f"/api/v1/books/{book['id']}").status_code == 204
    assert client.get(f"/api/v1/books/{book['id']}").status_code == 404
    assert client.delete(f"/api/v1/books/{book['id']}").status_code == 404

    events = [e.event_type for e in db.scalars(select(OutboxEvent).order_by(OutboxEvent.id))]
    assert events == ["book_created", "book_deleted"]
