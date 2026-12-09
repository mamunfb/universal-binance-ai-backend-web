from fastapi.testclient import TestClient
import pytest
from app import main
from app.main import app

client = TestClient(app)

@pytest.fixture(autouse=True)
def disable_private_api_auth_for_unit_tests(monkeypatch):
    monkeypatch.setattr(main.settings, "app_env", "development")
    monkeypatch.setattr(main.settings, "personal_api_key", "")
    monkeypatch.setattr(main.settings, "ai_client_api_keys", "{}")

def test_phase_twelve_is_incomplete_without_local_streams(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main.settings, "order_book_collector_enabled", False)
    monkeypatch.setattr(main.settings, "aggregate_trade_collector_enabled", False)
    payload = client.get("/api/v1/research/phase-12").json()
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["manipulation_conclusion"] == "NOT_ESTABLISHED"
    assert payload["anomaly_candidates"] == []
    assert payload["trading_enabled"] is False

def test_phase_twelve_preserves_blocked_prerequisite(monkeypatch):
    async def blocked_phase_four(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_four", blocked_phase_four)
    payload = client.get("/api/v1/research/phase-12").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["manipulation_conclusion"] == "NOT_ESTABLISHED"
