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

def test_phase_sixteen_preserves_blocked_phase_fifteen(monkeypatch):
    async def blocked_phase_fifteen(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_fifteen", blocked_phase_fifteen)
    payload = client.get("/api/v1/research/phase-16").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["risk_plan"] is None
    assert payload["timing"] is None
    assert payload["trading_enabled"] is False

def test_phase_sixteen_requires_explicit_risk_and_timing_inputs(monkeypatch):
    async def completed_phase_fifteen(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_fifteen", completed_phase_fifteen)
    payload = client.get("/api/v1/research/phase-16?mode=spot&symbol=BTCUSDT").json()
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["data_readiness"] == "USER_INPUT_REQUIRED"
    assert payload["risk_plan"] is None
    assert any("entry" in item.lower() for item in payload["limitations"])
    assert any("timestamps" in item.lower() for item in payload["limitations"])
