"""HubSpot adapter, tested against httpx.MockTransport. Never the live API."""

import json

import httpx
import pytest

from leadqual.crm import HubSpotCRM
from leadqual.ingest import ingest_form
from leadqual.models import Decision, ScoreResult

from .conftest import model_answer


def decision() -> Decision:
    result = ScoreResult.model_validate(model_answer())
    return Decision(lead_id="lead_1", tier="hot", score=90, confidence=0.9, route="crm",
                    route_reason="hot lead", flags=[], result=result)


def lead():
    return ingest_form({"name": "Ana Silva", "email": "Ana@Duarte.pt", "company": "Duarte",
                        "message": "demo"})


def make_crm(handler) -> HubSpotCRM:
    client = httpx.Client(base_url="https://api.hubapi.com", transport=httpx.MockTransport(handler))
    return HubSpotCRM(token="test-token", client=client)


def test_upsert_by_email_then_note():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        assert request.headers["authorization"] == "Bearer test-token"
        if request.url.path == "/crm/v3/objects/contacts/batch/upsert":
            return httpx.Response(200, json={"status": "COMPLETE", "results": [{"id": "501"}]})
        if request.url.path == "/crm/v3/objects/notes":
            return httpx.Response(201, json={"id": "9001"})
        return httpx.Response(404)

    assert make_crm(handler).push(lead(), decision()) == "501"
    upsert = json.loads(seen[0].content)["inputs"][0]
    assert upsert["idProperty"] == "email" and upsert["id"] == "ana@duarte.pt"  # dedupe key
    assert upsert["properties"]["firstname"] == "Ana" and upsert["properties"]["lastname"] == "Silva"
    note = json.loads(seen[1].content)
    assert "HOT (90/100" in note["properties"]["hs_note_body"]
    assoc = note["associations"][0]
    assert assoc["to"]["id"] == "501" and assoc["types"][0]["associationTypeId"] == 202


def test_http_error_is_raised():
    crm = make_crm(lambda request: httpx.Response(401, json={"message": "bad token"}))
    with pytest.raises(httpx.HTTPStatusError):
        crm.push(lead(), decision())


def test_missing_token_fails_fast(monkeypatch):
    monkeypatch.delenv("HUBSPOT_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="HUBSPOT_TOKEN"):
        HubSpotCRM()


def test_lead_without_email_is_refused():
    crm = make_crm(lambda request: httpx.Response(200))
    with pytest.raises(ValueError):
        crm.push(ingest_form({"message": "hi"}), decision())
