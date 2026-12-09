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


def test_phase_three_is_blocked_when_phase_two_is_blocked(monkeypatch):
    async def fake_phase_two(**kwargs):
        return {
            "phase_status": "BLOCKED", "requested_symbols": ["BTC"],
            "source_urls": [], "configured_source_count": 0,
            "successful_source_count": 0, "failed_source_count": 0,
            "raw_item_count": 0, "unique_url_count": 0, "items": [],
        }

    monkeypatch.setattr(main, "research_phase_two", fake_phase_two)
    response = client.get("/api/v1/research/phase-3?symbols=BTC")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_status"] == "BLOCKED"
    assert payload["analyzed_item_count"] == 0
    assert payload["candidate_selection_allowed"] is False


def test_phase_three_returns_transparent_catalyst_counts(monkeypatch):
    async def fake_phase_two(**kwargs):
        return {
            "phase_status": "COMPLETED", "requested_symbols": ["BTC"],
            "source_urls": ["https://example.test/rss"], "configured_source_count": 1,
            "successful_source_count": 1, "failed_source_count": 0,
            "raw_item_count": 1, "unique_url_count": 1,
            "items": [{"title": "Bitcoin listing approved", "verification_status": "CONFIRMED"}],
        }

    def fake_analyze(items):
        return [{**items[0], "catalyst": {"direction": "BULLISH", "eligible_for_signal_review": True}}]

    monkeypatch.setattr(main, "research_phase_two", fake_phase_two)
    monkeypatch.setattr(main, "analyze_catalysts", fake_analyze)
    response = client.get("/api/v1/research/phase-3?symbols=BTC")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["direction_counts"]["BULLISH"] == 1
    assert payload["verification_status_counts"]["CONFIRMED"] == 1
    assert payload["eligible_for_signal_review_count"] == 1
    assert payload["trading_enabled"] is False
