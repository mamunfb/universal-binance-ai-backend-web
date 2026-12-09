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

def test_phase_seven_stops_when_phase_four_is_blocked(monkeypatch):
    async def blocked_phase_four(**kwargs):
        return {"phase_status": "BLOCKED"}
    async def should_not_run(**kwargs):
        raise AssertionError("order book must not run when Phase 4 is blocked")
    monkeypatch.setattr(main, "research_phase_four", blocked_phase_four)
    monkeypatch.setattr(main, "order_book_liquidity_intelligence", should_not_run)
    payload = client.get("/api/v1/research/phase-7").json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["analyses"] == []
    assert payload["candidate_selection_allowed"] is False

def test_phase_seven_keeps_order_book_metrics_descriptive(monkeypatch):
    async def completed_phase_four(**kwargs):
        return {"phase_status": "COMPLETED"}
    async def fake_order_book(**kwargs):
        return {"status": "COMPLETED", "symbol": kwargs["symbol"], "spread_bps": 2.5, "depth": {"bid": 100, "ask": 120}}
    monkeypatch.setattr(main, "research_phase_four", completed_phase_four)
    monkeypatch.setattr(main, "order_book_liquidity_intelligence", fake_order_book)
    payload = client.get("/api/v1/research/phase-7?symbols=BTCUSDT").json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["analyzed_symbol_count"] == 1
    assert payload["analyses"][0]["spread_bps"] == 2.5
    assert payload["trading_enabled"] is False
    assert payload["probability_status"] == "NOT_ESTABLISHED"
