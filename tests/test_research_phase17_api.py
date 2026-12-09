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

def test_phase_seventeen_preserves_blocked_phase_sixteen(monkeypatch):
    async def blocked_phase_sixteen(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_sixteen", blocked_phase_sixteen)
    payload = client.get("/api/v1/research/phase-17").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["candidate_board"] == []
    assert payload["ranked_candidates"] == []
    assert payload["final_ranking_allowed"] is False

def test_phase_seventeen_never_populates_board_before_twenty_phases(monkeypatch):
    async def completed_phase_sixteen(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_sixteen", completed_phase_sixteen)
    payload = client.get("/api/v1/research/phase-17?mode=spot").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "FINAL_RANKING_ENGINE_UNAVAILABLE"
    assert payload["ranking_gate"]["required_completed_phase_count"] == 20
    assert payload["candidate_board"] == []
    assert any("20-phase" in item for item in payload["limitations"])
