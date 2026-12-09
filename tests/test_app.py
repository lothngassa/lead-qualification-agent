import pytest
from fastapi.testclient import TestClient

from leadqual.app import MAX_BODY_BYTES, JsonFormatter, create_app

from .conftest import FakeBackend

SECRET = {"X-Webhook-Secret": "s3cret"}


@pytest.fixture
def client(make_pipeline, monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "s3cret")
    return TestClient(create_app(make_pipeline(FakeBackend())))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_wrong_or_missing_secret_is_rejected(client):
    assert client.post("/leads/form", json={"message": "hi"}).status_code == 401
    assert client.post("/leads/form", json={}, headers={"X-Webhook-Secret": "nope"}).status_code == 401


def test_unconfigured_secret_refuses_everything(make_pipeline, monkeypatch):
    monkeypatch.delenv("WEBHOOK_SECRET", raising=False)
    client = TestClient(create_app(make_pipeline(FakeBackend())))
    assert client.post("/leads/form", json={}, headers=SECRET).status_code == 503


def test_form_lead_returns_decision(client):
    resp = client.post("/leads/form", headers=SECRET,
                       json={"email": "ops@haulier.de", "company": "Haulier", "message": "Demo for 40 trucks"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["tier"] == "hot" and body["route"] == "crm" and body["result"]["score"] == 90


def test_email_lead_accepts_raw_text(client):
    raw = "From: Ops <ops@haulier.de>\nSubject: Quote\n\nQuote for 40 trucks please.\n"
    resp = client.post("/leads/email", headers=SECRET, content=raw.encode())
    assert resp.status_code == 200 and resp.json()["route"] == "crm"


def test_body_size_limit(client):
    big = b"x" * (MAX_BODY_BYTES + 1)
    assert client.post("/leads/email", headers=SECRET, content=big).status_code == 413


def test_bad_json_and_empty_email(client):
    assert client.post("/leads/form", headers=SECRET, content=b"not json").status_code == 400
    assert client.post("/leads/form", headers=SECRET, json=[1, 2]).status_code == 400
    assert client.post("/leads/email", headers=SECRET, content=b"  ").status_code == 400


def test_logs_hold_no_pii(client, caplog):
    caplog.set_level("INFO", logger="leadqual")
    client.post("/leads/form", headers=SECRET,
                json={"name": "Jane Roe", "email": "jane@haulier.de", "message": "Demo for 40 trucks"})
    out = "\n".join(JsonFormatter().format(r) for r in caplog.records)
    assert '"event": "lead_decided"' in out and "lead_id" in out
    assert "jane" not in out.lower() and "Demo for 40" not in out
