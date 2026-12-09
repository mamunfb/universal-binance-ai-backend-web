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

def test_phase_thirteen_preserves_blocked_phase_twelve(monkeypatch):
    async def blocked_phase_twelve(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_twelve", blocked_phase_twelve)
    payload = client.get("/api/v1/research/phase-13").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["analyses"] == []
    assert payload["probability_status"] == "NOT_ESTABLISHED"

def test_phase_thirteen_does_not_substitute_spot_for_futures(monkeypatch):
    async def completed_phase_twelve(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_twelve", completed_phase_twelve)
    payload = client.get("/api/v1/research/phase-13?mode=futures").json()
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["data_readiness"] == "SPOT_ANALYZER_ONLY"
    assert payload["analyses"] == []

def test_phase_thirteen_returns_descriptive_alignment(monkeypatch):
    async def completed_phase_twelve(**kwargs):
        return {"phase_status": "COMPLETED"}
    async def fake_analyzer(provider, symbol):
        return {"status": "COMPLETED", "symbol": symbol, "alignment": "MIXED_OR_NEUTRAL"}
    monkeypatch.setattr(main, "research_phase_twelve", completed_phase_twelve)
    monkeypatch.setattr(main, "analyze_multiple_timeframes", fake_analyzer)
    monkeypatch.setattr(main, "get_spot_provider", lambda: object())
    payload = client.get("/api/v1/research/phase-13?symbols=BTCUSDT,ETHUSDT").json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["analyzed_symbol_count"] == 2
    assert payload["analyses"][0]["alignment"] == "MIXED_OR_NEUTRAL"
    assert payload["candidate_selection_allowed"] is False
