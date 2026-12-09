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

def test_phase_five_blocks_when_binance_context_is_blocked(monkeypatch):
    async def fake_btc(_provider):
        return {"status": "BLOCKED", "source": "Binance Spot public REST API"}
    async def fake_global(**kwargs):
        return {"status": "OK", "source": "CoinGecko public API", "items": []}
    monkeypatch.setattr(main, "analyze_btc_market_condition", fake_btc)
    monkeypatch.setattr(main, "global_market_snapshot", fake_global)
    response = client.get("/api/v1/research/phase-5")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["candidate_selection_allowed"] is False
    assert payload["final_ranking_allowed"] is False
    assert payload["probability_status"] == "NOT_ESTABLISHED"

def test_phase_five_is_descriptive_only_when_evidence_is_complete(monkeypatch):
    async def fake_btc(_provider):
        return {"status": "COMPLETED", "regime": "MIXED_OR_TRANSITIONAL"}
    async def fake_global(**kwargs):
        return {"status": "OK", "source": "CoinGecko public API", "items": [{"id": "bitcoin"}]}
    monkeypatch.setattr(main, "analyze_btc_market_condition", fake_btc)
    monkeypatch.setattr(main, "global_market_snapshot", fake_global)
    payload = client.get("/api/v1/research/phase-5").json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["binance_context"]["regime"] == "MIXED_OR_TRANSITIONAL"
    assert payload["trading_enabled"] is False
    assert any("not a forecast" in item for item in payload["limitations"])
