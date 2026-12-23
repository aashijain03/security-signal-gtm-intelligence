from app.config import get_settings
from app.models import Account, Evidence
from tests.conftest import SAMPLE_CSV

HEADERS = {"X-Webhook-Secret": "test-secret"}
PAYLOAD = {
    "company_name": "Example Technologies",
    "domain": "https://www.Example.com/x",
    "industry": "B2B SaaS",
    "evidence": [{"source_url": "https://example.com/trust",
                  "evidence_text": "Illustrative: preparing for SOC 2.",
                  "evidence_type": "trust_page", "evidence_date": "2026-01-10"}],
}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_webhook_is_idempotent(client, db):
    first = client.post("/api/webhooks/accounts", json=PAYLOAD, headers=HEADERS)
    second = client.post("/api/webhooks/accounts", json=PAYLOAD, headers=HEADERS)
    assert (first.status_code, first.json()["outcome"]) == (201, "created")
    assert (second.status_code, second.json()["outcome"]) == (200, "unchanged")
    assert second.json()["account_id"] == first.json()["account_id"]
    assert db.query(Account).count() == db.query(Evidence).count() == 1


def test_webhook_rejects_bad_input_and_bad_secret(client, db):
    assert client.post("/api/webhooks/accounts", json=PAYLOAD).status_code == 401
    bad = client.post("/api/webhooks/accounts", json={"domain": "x"}, headers=HEADERS)
    assert bad.status_code == 422
    assert db.query(Account).count() == 0


def test_webhook_disabled_without_secret(client, monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "")
    get_settings.cache_clear()
    assert client.post("/api/webhooks/accounts", json=PAYLOAD, headers=HEADERS).status_code == 503


def test_api_workflow(client):
    files = {"file": ("s.csv", SAMPLE_CSV.read_bytes(), "text/csv")}
    preview = client.post("/api/accounts/import?dry_run=true", files=files)
    assert preview.json()["status"] == "preview"
    assert client.get("/api/accounts").json() == []
    assert client.post("/api/accounts/import", files=files).json()["accounts_created"] == 9

    accounts = client.get("/api/accounts").json()
    assert accounts[0]["priority_score"] >= accounts[-1]["priority_score"]
    high = client.get("/api/accounts", params={"band": "High"}).json()
    assert high and all(a["priority_score"] >= 70 for a in high)
    assert [a["domain"] for a in client.get("/api/accounts?q=orbit").json()] == ["orbitstack.example"]
    assert client.get("/api/accounts?signal_type=funding_growth").json()

    account_id = accounts[0]["id"]
    detail = client.get(f"/api/accounts/{account_id}").json()
    assert detail["is_illustrative"] and detail["why_now"]["summary"]
    assert detail["score"]["score"] == detail["priority_score"]
    assert client.get(f"/api/accounts/{account_id}/evidence").json()
    assert client.post(f"/api/accounts/{account_id}/analyze").json()["score"] == detail["priority_score"]
    assert client.post(f"/api/accounts/{account_id}/outreach-draft").status_code == 409
    assert client.post(f"/api/accounts/{account_id}/research").json()["status"] == "success"
    draft = client.post(f"/api/accounts/{account_id}/outreach-draft").json()
    assert "review before use" in draft["label"]
    types = {r["run_type"] for r in client.get("/api/pipeline/runs").json()}
    assert types == {"csv_import", "analysis", "ai_research"}
    assert client.get("/api/accounts/9999").status_code == 404
    assert client.post("/api/accounts/import", files={"file": ("a.txt", b"x")}).status_code == 400
