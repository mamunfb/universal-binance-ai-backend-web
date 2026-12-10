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


def test_phase_two_is_blocked_without_configured_sources(monkeypatch):
    monkeypatch.setattr(main.settings, "news_rss_feeds", "")
    response = client.get("/api/v1/research/phase-2?symbols=BTC,ETH")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_number"] == 2
    assert payload["phase_status"] == "BLOCKED"
    assert payload["returned_count"] == 0
    assert payload["source_freshness"]["status"] == "UNKNOWN"
    assert payload["candidate_selection_allowed"] is False


def test_phase_two_reports_source_counts_and_items(monkeypatch):
    monkeypatch.setattr(main.settings, "news_rss_feeds", "Trusted=https://example.test/rss")

    async def fake_collect(*args, **kwargs):
        return {
            "status": "COMPLETED", "generated_at": "2026-12-09T00:00:00+00:00",
            "window_hours": 72, "configured_source_count": 1,
            "successful_source_count": 1, "failed_source_count": 0,
            "failure_details": [], "raw_item_count": 2, "unique_url_count": 2,
            "returned_count": 2, "verification_status_counts": {"CONFIRMED": 0, "PARTIALLY_CONFIRMED": 0, "UNVERIFIED": 2, "EXPIRED": 0, "FALSE": 0},
            "items": [{"id": "1"}, {"id": "2"}],
            "verification_policy": "test policy", "coverage_warning": "configured feeds only",
        }

    monkeypatch.setattr(main, "collect_news_intelligence", fake_collect)
    response = client.get("/api/v1/research/phase-2?symbols=BTC,ETH")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_status"] == "COMPLETED"
    assert payload["configured_source_count"] == 1
    assert payload["returned_count"] == 2
    assert payload["source_urls"] == ["https://example.test/rss"]


def test_phase_two_preserves_incomplete_source_status(monkeypatch):
    monkeypatch.setattr(main.settings, "news_rss_feeds", "A=https://a.test/rss;B=https://b.test/rss")

    async def fake_collect(*args, **kwargs):
        return {
            "status": "INCOMPLETE", "generated_at": "2026-12-09T00:00:00+00:00",
            "window_hours": 72, "configured_source_count": 2,
            "successful_source_count": 1, "failed_source_count": 1,
            "failure_details": [{"source": "B"}], "raw_item_count": 1,
            "unique_url_count": 1, "returned_count": 1,
            "verification_status_counts": {"CONFIRMED": 0, "PARTIALLY_CONFIRMED": 0, "UNVERIFIED": 1, "EXPIRED": 0, "FALSE": 0},
            "items": [{"id": "1"}], "verification_policy": "test", "coverage_warning": "partial",
        }

    monkeypatch.setattr(main, "collect_news_intelligence", fake_collect)
    response = client.get("/api/v1/research/phase-2")
    assert response.status_code == 200
    assert response.json()["phase_status"] == "INCOMPLETE"
    assert response.json()["failed_source_count"] == 1
