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

def test_phase_twenty_preserves_blocked_phase_nineteen(monkeypatch):
    async def blocked_phase_nineteen(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_nineteen", blocked_phase_nineteen)
    payload = client.get("/api/v1/research/phase-20").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["report"] is None
    assert payload["decision"] is None
    assert payload["candidate_board"] == []
    assert payload["final_ranking_allowed"] is False

def test_phase_twenty_blocks_without_end_to_end_orchestrator(monkeypatch):
    async def completed_phase_nineteen(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_nineteen", completed_phase_nineteen)
    payload = client.get("/api/v1/research/phase-20?mode=spot").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "REPORT_ORCHESTRATOR_UNAVAILABLE"
    assert payload["report_status"] == "NOT_ESTABLISHED"
    assert payload["candidate_board"] == []
    assert any("all 20 phase" in item for item in payload["limitations"])
