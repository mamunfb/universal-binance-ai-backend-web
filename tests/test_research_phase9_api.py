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

def test_phase_nine_blocks_without_verified_fundamental_provider(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    payload = client.get("/api/v1/research/phase-9?symbols=AAAUSDT").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["provider_status"] == "NOT_CONFIGURED"
    assert payload["analyses"] == []
    assert payload["candidate_selection_allowed"] is False
    assert payload["probability_status"] == "NOT_ESTABLISHED"

def test_phase_nine_preserves_upstream_blocked_status(monkeypatch):
    async def blocked_phase_four(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_four", blocked_phase_four)
    payload = client.get("/api/v1/research/phase-9").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["phase_4_status"] == "BLOCKED"
    assert "Unlock/vesting schedule and future dilution" in payload["missing_evidence"]
    assert payload["trading_enabled"] is False
