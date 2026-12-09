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


def test_phase_four_is_blocked_when_phase_one_is_blocked(monkeypatch):
    async def fake_phase_one(**kwargs):
        return {"phase_status": "BLOCKED", "market_results": {}}

    async def fake_phase_three(**kwargs):
        return {"phase_status": "COMPLETED", "items": []}

    monkeypatch.setattr(main, "research_phase_one", fake_phase_one)
    monkeypatch.setattr(main, "research_phase_three", fake_phase_three)
    response = client.get("/api/v1/research/phase-4?mode=spot")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["candidate_count"] == 0
    assert payload["candidate_selection_allowed"] is False


def test_phase_four_deduplicates_assets_and_keeps_candidates_pending(monkeypatch):
    async def fake_phase_one(**kwargs):
        return {
            "phase_status": "INCOMPLETE",
            "market_results": {"spot": [
                {"symbol": "AAAUSDT", "base_asset": "AAA", "quote_asset": "USDT", "quote_volume_24h": 500, "price_change_percent_24h": 2},
                {"symbol": "AAAUSDC", "base_asset": "AAA", "quote_asset": "USDC", "quote_volume_24h": 900, "price_change_percent_24h": 3},
                {"symbol": "BBBUSDT", "base_asset": "BBB", "quote_asset": "USDT", "quote_volume_24h": 700, "price_change_percent_24h": -1},
            ]},
        }

    async def fake_phase_three(**kwargs):
        return {"phase_status": "COMPLETED", "items": []}

    monkeypatch.setattr(main, "research_phase_one", fake_phase_one)
    monkeypatch.setattr(main, "research_phase_three", fake_phase_three)
    response = client.get("/api/v1/research/phase-4?mode=spot")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["candidate_count"] == 2
    assert [item["base_asset"] for item in payload["candidates"]] == ["AAA", "BBB"]
    assert all(item["initial_filter_status"] == "PENDING_LATER_PHASES" for item in payload["candidates"])
    assert payload["final_ranking_allowed"] is False
