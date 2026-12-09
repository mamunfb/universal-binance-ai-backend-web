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

def test_phase_fourteen_preserves_blocked_phase_thirteen(monkeypatch):
    async def blocked_phase_thirteen(**kwargs):
        return {"phase_status": "BLOCKED"}
    monkeypatch.setattr(main, "research_phase_thirteen", blocked_phase_thirteen)
    payload = client.get("/api/v1/research/phase-14?mode=futures").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["data_readiness"] == "BLOCKED_BY_PREREQUISITE"
    assert payload["historical_validation"] is None
    assert payload["probability_status"] == "NOT_ESTABLISHED"

def test_phase_fourteen_does_not_substitute_futures_for_spot(monkeypatch):
    async def completed_phase_thirteen(**kwargs):
        return {"phase_status": "COMPLETED"}
    monkeypatch.setattr(main, "research_phase_thirteen", completed_phase_thirteen)
    payload = client.get("/api/v1/research/phase-14?mode=spot").json()
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["data_readiness"] == "USD_M_SNAPSHOT_EVALUATOR_ONLY"
    assert payload["historical_validation"] is None

def test_phase_fourteen_returns_incomplete_without_stored_signals(monkeypatch):
    async def completed_phase_thirteen(**kwargs):
        return {"phase_status": "COMPLETED"}
    class FakeEvaluator:
        def __init__(self, signals, klines):
            pass
        def evaluate(self, **kwargs):
            return {"status": "NO_STORED_SIGNALS", "evaluated_signal_count": 0}
    monkeypatch.setattr(main, "research_phase_thirteen", completed_phase_thirteen)
    monkeypatch.setattr(main, "HistoricalSignalPerformance", FakeEvaluator)
    payload = client.get("/api/v1/research/phase-14?mode=futures&symbol=BTCUSDT").json()
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["data_readiness"] == "NO_STORED_SIGNALS"
    assert payload["historical_validation"]["evaluated_signal_count"] == 0

def test_phase_fourteen_completed_result_remains_observational(monkeypatch):
    async def completed_phase_thirteen(**kwargs):
        return {"phase_status": "COMPLETED"}
    class FakeEvaluator:
        def __init__(self, signals, klines):
            pass
        def evaluate(self, **kwargs):
            return {"status": "COMPLETED", "evaluated_signal_count": 12, "horizons": {"1": {"sample_size": 12}}}
    monkeypatch.setattr(main, "research_phase_thirteen", completed_phase_thirteen)
    monkeypatch.setattr(main, "HistoricalSignalPerformance", FakeEvaluator)
    payload = client.get("/api/v1/research/phase-14?mode=futures&symbol=BTCUSDT").json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["candidate_selection_allowed"] is False
    assert any("not an execution-aware strategy backtest" in x for x in payload["limitations"])
