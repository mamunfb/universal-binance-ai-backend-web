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

def test_run_all_stops_at_first_blocked_phase(monkeypatch):
    calls = []
    async def blocked_phase_one(**kwargs):
        calls.append(1)
        return {"phase_status": "BLOCKED"}
    async def should_not_run(**kwargs):
        raise AssertionError("later phase must not run after a blocked phase")
    monkeypatch.setattr(main, "research_phase_one", blocked_phase_one)
    monkeypatch.setattr(main, "research_phase_two", should_not_run)
    payload = client.get("/api/v1/research/run-all?mode=spot&symbol=BTCUSDT").json()
    assert payload["run_status"] == "STOPPED"
    assert payload["executed_phase_count"] == 1
    assert payload["stopped_at_phase"] == 1
    assert payload["phase_results"][0]["phase_status"] == "BLOCKED"
    assert payload["candidate_board"] == []
    assert payload["final_ranking_allowed"] is False
    assert calls == [1]

def test_run_all_returns_ordered_blocked_records_for_unexecuted_phases(monkeypatch):
    async def blocked_phase_one(**kwargs):
        return {"phase_status": "BLOCKED"}

    monkeypatch.setattr(main, "research_phase_one", blocked_phase_one)
    payload = client.get("/api/v1/research/run-all?mode=spot").json()

    assert payload["executed_phase_count"] == 1
    assert len(payload["phase_results"]) == 20
    assert [phase["phase_number"] for phase in payload["phase_results"]] == list(range(1, 21))
    assert payload["phase_results"][1]["phase_status"] == "BLOCKED"
    assert payload["phase_results"][1]["details"]["error_code"] == "PREREQUISITE_PHASE_NOT_COMPLETED"

def test_run_all_never_publishes_board_or_decision_when_phase_incomplete(monkeypatch):
    async def incomplete_phase_one(**kwargs):
        return {"phase_status": "INCOMPLETE", "data_readiness": "UPSTREAM"}
    monkeypatch.setattr(main, "research_phase_one", incomplete_phase_one)
    payload = client.get("/api/v1/research/run-all?mode=futures").json()
    assert payload["run_status"] == "STOPPED"
    assert payload["candidate_board"] == []
    assert payload["report"] is None
    assert payload["decision"] is None
    assert payload["probability_status"] == "NOT_ESTABLISHED"


def test_run_all_legacy_partial_preview_continues_after_incomplete(monkeypatch):
    async def incomplete_phase_one(**kwargs):
        return {"phase_status": "INCOMPLETE", "data_readiness": "UPSTREAM"}

    async def blocked_phase_two(**kwargs):
        return {"phase_status": "BLOCKED", "data_readiness": "NO_NEWS_SOURCES"}

    monkeypatch.setattr(main, "research_phase_one", incomplete_phase_one)
    monkeypatch.setattr(main, "research_phase_two", blocked_phase_two)
    payload = client.get("/api/v1/research/run-all?mode=spot&allow_partial=true").json()
    assert payload["allow_partial"] is True
    assert payload["executed_phase_count"] == 2
    assert payload["stopped_at_phase"] == 2
    assert payload["phase_results"][0]["phase_status"] == "INCOMPLETE"
    assert payload["candidate_board"] == []
    assert payload["final_ranking_allowed"] is False

def test_run_all_passes_route_defaults_to_phase_one_callable(monkeypatch):
    received = {}

    async def blocked_phase_one(**kwargs):
        received.update(kwargs)
        return {"phase_status": "BLOCKED"}

    monkeypatch.setattr(main, "research_phase_one", blocked_phase_one)
    payload = client.get("/api/v1/research/run-all?mode=spot").json()

    assert payload["stopped_at_phase"] == 1
    assert received == {"mode": "spot", "quote_asset": None, "min_quote_volume": 0.0, "perpetual_only": False}

def test_run_all_exposes_bounded_nested_coverage_details(monkeypatch):
    async def blocked_phase_one(**kwargs):
        return {
            "phase_status": "BLOCKED",
            "coverage_accounting": {
                "spot": {
                    "status": "FAILED",
                    "error_code": "UPSTREAM_UNAVAILABLE",
                    "error": "upstream request was blocked",
                    "total_available": 0,
                }
            },
        }

    monkeypatch.setattr(main, "research_phase_one", blocked_phase_one)
    payload = client.get("/api/v1/research/run-all?mode=spot").json()
    details = payload["phase_results"][0]["details"]

    assert details["coverage_summary"]["spot"]["error_code"] == "UPSTREAM_UNAVAILABLE"
    assert details["coverage_summary"]["spot"]["total_available"] == 0


def test_run_all_exposes_run_identity_timezone_and_phase_evidence(monkeypatch):
    async def blocked_phase_one(**kwargs):
        return {
            "phase_status": "BLOCKED",
            "generated_at_utc": "2026-12-10T00:00:00+00:00",
            "source_urls": ["https://api.binance.com/api/v3/exchangeInfo"],
            "missing_metrics": ["order_book_depth"],
            "limitations": ["Upstream unavailable"],
        }

    monkeypatch.setattr(main, "research_phase_one", blocked_phase_one)
    payload = client.get("/api/v1/research/run-all?mode=spot").json()

    assert payload["run_id"].startswith("research-")
    assert payload["requested_timezone"] == "Asia/Dhaka (BST, UTC+06:00)"
    assert payload["generated_at_bst"].endswith("+06:00")
    phase = payload["phase_results"][0]
    assert phase["generated_at_utc"] == "2026-12-10T00:00:00+00:00"
    assert phase["source_urls"] == ["https://api.binance.com/api/v3/exchangeInfo"]
    assert phase["missing_data"] == ["order_book_depth"]
    assert phase["freshness"] == "UNKNOWN"

def test_run_all_records_orchestrator_timestamp_when_phase_omits_one(monkeypatch):
    async def blocked_phase_one(**kwargs):
        return {"phase_status": "BLOCKED"}

    monkeypatch.setattr(main, "research_phase_one", blocked_phase_one)
    payload = client.get("/api/v1/research/run-all?mode=spot").json()

    phase = payload["phase_results"][0]
    assert phase["generated_at_utc"].endswith("+00:00")
    assert phase["phase_started_at_utc"].endswith("+00:00")
    assert phase["phase_completed_at_utc"].endswith("+00:00")
    assert phase["phase_duration_ms"] >= 0
    assert payload["phase_results"][1]["phase_started_at_utc"] is None
    assert payload["phase_results"][1]["freshness"] == "NOT_EXECUTED"
