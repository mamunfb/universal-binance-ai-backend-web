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

def test_phase_nineteen_preserves_blocked_phase_eighteen(monkeypatch):
    async def blocked_phase_eighteen(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_eighteen", blocked_phase_eighteen)
    payload = client.get("/api/v1/research/phase-19").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["audit_findings"] == []
    assert payload["entry_window"] is None
    assert payload["audit_status"] == "NOT_ESTABLISHED"

def test_phase_nineteen_blocks_without_live_audit_workflow(monkeypatch):
    async def completed_phase_eighteen(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_eighteen", completed_phase_eighteen)
    payload = client.get("/api/v1/research/phase-19?mode=spot").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "SIGNAL_AUDIT_WORKFLOW_UNAVAILABLE"
    assert payload["candidate_selection_allowed"] is False
    assert any("live recheck" in item for item in payload["limitations"])
