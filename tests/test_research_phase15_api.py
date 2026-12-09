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

def test_phase_fifteen_preserves_blocked_phase_fourteen(monkeypatch):
    async def blocked_phase_fourteen(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_fourteen", blocked_phase_fourteen)
    payload = client.get("/api/v1/research/phase-15").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["probability_status"] == "NOT_ESTABLISHED"
    assert payload["probability"] is None
    assert payload["forecast"] is None

def test_phase_fifteen_blocks_without_validated_model(monkeypatch):
    async def completed_phase_fourteen(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_fourteen", completed_phase_fourteen)
    payload = client.get("/api/v1/research/phase-15?mode=spot&symbol=BTCUSDT").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "VALIDATED_MODEL_UNAVAILABLE"
    assert payload["model_status"] == "NOT_CONFIGURED"
    assert payload["probability"] is None
    assert payload["candidate_selection_allowed"] is False
    assert any("calibration" in item for item in payload["limitations"])
