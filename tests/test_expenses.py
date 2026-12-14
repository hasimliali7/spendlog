import pytest
from fastapi.testclient import TestClient

from spendlog.server import app

AUTH = {"Authorization": "Bearer test-secret"}
LUNCH = {"title": "Lunch", "amount": "12.50", "category": "food", "spent_on": "2025-03-01"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPENDLOG_TOKEN", "test-secret")
    monkeypatch.setenv("SPENDLOG_DB", str(tmp_path / "t.sqlite3"))
    with TestClient(app) as c:
        yield c


def test_requires_token(client):
    assert client.get("/expenses").status_code == 401
    assert client.get("/expenses", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_create_and_read(client):
    r = client.post("/expenses", json=LUNCH, headers=AUTH)
    assert r.status_code == 201
    body = r.json()
    assert body["amount"] == "12.50" and body["note"] is None
    assert client.get(f"/expenses/{body['id']}", headers=AUTH).json() == body


@pytest.mark.parametrize(
    "bad",
    [{"amount": "0"}, {"amount": "1.234"}, {"category": "yachts"}, {"title": "  "}, {"id": 5}],
)
def test_validation(client, bad):
    r = client.post("/expenses", json={**LUNCH, **bad}, headers=AUTH)
    assert r.status_code == 422


def test_sql_injection_text_is_stored_literally(client):
    evil = "x'); DROP TABLE expenses;--"
    client.post("/expenses", json={**LUNCH, "title": evil}, headers=AUTH)
    rows = client.get("/expenses", headers=AUTH).json()
    assert rows[0]["title"] == evil


def test_patch(client):
    new_id = client.post("/expenses", json=LUNCH, headers=AUTH).json()["id"]
    r = client.patch(f"/expenses/{new_id}", json={"amount": "20", "note": "team"}, headers=AUTH)
    assert r.json()["amount"] == "20.00" and r.json()["note"] == "team"
    assert client.patch(f"/expenses/{new_id}", json={}, headers=AUTH).status_code == 422
    assert client.patch(f"/expenses/{new_id}", json={"title": None}, headers=AUTH).status_code == 422
    assert client.patch("/expenses/999", json={"note": "x"}, headers=AUTH).status_code == 404


def test_filter_and_pagination(client):
    for i in range(5):
        client.post("/expenses", json={**LUNCH, "title": f"e{i}"}, headers=AUTH)
    client.post("/expenses", json={**LUNCH, "category": "fun", "spent_on": "2025-04-01"}, headers=AUTH)
    assert len(client.get("/expenses?limit=2", headers=AUTH).json()) == 2
    assert len(client.get("/expenses?category=fun", headers=AUTH).json()) == 1
    assert len(client.get("/expenses?start=2025-03-15", headers=AUTH).json()) == 1


def test_summary(client):
    client.post("/expenses", json=LUNCH, headers=AUTH)
    client.post("/expenses", json={**LUNCH, "amount": "7.50"}, headers=AUTH)
    client.post("/expenses", json={**LUNCH, "amount": "30", "category": "fun"}, headers=AUTH)
    s = client.get("/expenses/summary", headers=AUTH).json()
    assert s["grand_total"] == "50.00"
    assert s["by_category"][0] == {"category": "fun", "count": 1, "total": "30.00"}


def test_delete(client):
    new_id = client.post("/expenses", json=LUNCH, headers=AUTH).json()["id"]
    assert client.delete(f"/expenses/{new_id}", headers=AUTH).status_code == 204
    assert client.get(f"/expenses/{new_id}", headers=AUTH).status_code == 404
    assert client.delete(f"/expenses/{new_id}", headers=AUTH).status_code == 404
