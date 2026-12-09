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

def test_phase_eighteen_preserves_blocked_phase_seventeen(monkeypatch):
    async def blocked_phase_seventeen(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_seventeen", blocked_phase_seventeen)
    payload = client.get("/api/v1/research/phase-18").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["review_findings"] == []
    assert payload["review_status"] == "NOT_ESTABLISHED"

def test_phase_eighteen_blocks_without_independent_workflow(monkeypatch):
    async def completed_phase_seventeen(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_seventeen", completed_phase_seventeen)
    payload = client.get("/api/v1/research/phase-18?mode=spot").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "RED_TEAM_WORKFLOW_UNAVAILABLE"
    assert payload["candidate_selection_allowed"] is False
    assert any("independent reviewer" in item for item in payload["limitations"])
