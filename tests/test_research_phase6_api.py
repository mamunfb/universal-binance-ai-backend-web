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

def test_phase_six_does_not_run_when_phase_four_is_blocked(monkeypatch):
    async def blocked_phase_four(**kwargs):
        return {"phase_status": "BLOCKED"}
    called = False
    async def should_not_run(*args, **kwargs):
        nonlocal called
        called = True
        return {"status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_four", blocked_phase_four)
    monkeypatch.setattr(main, "analyze_multiple_timeframes", should_not_run)
    payload = client.get("/api/v1/research/phase-6").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["analyses"] == []
    assert called is False
    assert payload["candidate_selection_allowed"] is False

def test_phase_six_keeps_technical_alignment_descriptive(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    async def fake_analysis(*args, **kwargs):
        return {"status": "COMPLETED", "symbol": "BTCUSDT", "alignment": "MIXED_OR_NEUTRAL"}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main, "analyze_multiple_timeframes", fake_analysis)
    payload = client.get("/api/v1/research/phase-6?symbols=BTCUSDT").json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["analyzed_symbol_count"] == 1
    assert payload["trading_enabled"] is False
    assert payload["probability_status"] == "NOT_ESTABLISHED"
