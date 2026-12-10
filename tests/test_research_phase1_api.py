from fastapi.testclient import TestClient
import pytest

from app import main
from app.main import app
from app.services.phase1_enrichment_store import PhaseOneEnrichmentStore

client = TestClient(app)


@pytest.fixture(autouse=True)
def disable_private_api_auth_for_unit_tests(monkeypatch):
    monkeypatch.setattr(main.settings, "app_env", "development")
    monkeypatch.setattr(main.settings, "personal_api_key", "")
    monkeypatch.setattr(main.settings, "ai_client_api_keys", "{}")


def _scan(status="COMPLETED", missing=None):
    return {
        "status": status,
        "phase_status": "INCOMPLETE" if missing else status,
        "total_available_pairs": 3,
        "eligible_symbols": 2,
        "scanned_symbols": 2,
        "matched_symbols": 2,
        "failed_symbols": 0,
        "unique_coin_count": 2,
        "stage1_missing_metrics": missing or [],
    }


def test_phase_one_spot_reports_incomplete_metrics_without_candidates(monkeypatch):
    async def fake_scan(*args):
        return _scan(missing=["order_book_depth", "market_cap"])

    monkeypatch.setattr(main, "scan_spot_markets", fake_scan)
    response = client.get("/api/v1/research/phase-1?mode=spot")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_number"] == 1
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["candidate_selection_allowed"] is False
    assert payload["coverage_accounting"]["spot"]["unique_assets"] == 2
    assert payload["missing_metrics"] == ["market_cap", "order_book_depth"]
    assert payload["freshness"] == "UNKNOWN"
    assert "retrieval time only" in payload["freshness_note"]


def test_phase_one_preserves_optional_quote_asset_filter(monkeypatch):
    captured = {}

    async def fake_scan(provider, quote_asset, min_quote_volume):
        captured["quote_asset"] = quote_asset
        return _scan()

    monkeypatch.setattr(main, "scan_spot_markets", fake_scan)
    response = client.get("/api/v1/research/phase-1?mode=spot&quote_asset=usdt")
    assert response.status_code == 200
    assert captured["quote_asset"] == "usdt"
    assert response.json()["quote_asset_filter"] == "USDT"


def test_phase_one_coverage_persists_chunks_without_unlocking_gate(monkeypatch, tmp_path):
    store = PhaseOneEnrichmentStore(str(tmp_path / "phase1.sqlite3"))
    monkeypatch.setattr(main, "phase1_enrichment_store", store)

    async def fake_phase_one(**kwargs):
        return {
            "phase_status": "INCOMPLETE",
            "coverage_accounting": {"spot": {"status": "COMPLETED"}},
            "market_results": {"spot": [
                {"symbol": "AAAUSDT", "quote_volume_24h": 3},
                {"symbol": "BBBUSDT", "quote_volume_24h": 2},
            ]},
        }

    async def fake_enrichment(*, symbols, interval, kline_limit, run_id=None):
        results = []
        for symbol in symbols.split(","):
            results.append({
                "symbol": symbol, "status": "COMPLETED",
                "order_book": {"status": "COMPLETED"},
                "volume_evidence": {"candle_count": 5},
                "market_cap_evidence": {"status": "AVAILABLE"},
            })
        store.save_results(run_id, results)
        return {"results": results}

    monkeypatch.setattr(main, "research_phase_one", fake_phase_one)
    monkeypatch.setattr(main, "research_phase_one_enrichment", fake_enrichment)

    first = client.get("/api/v1/research/phase-1/enrichment/coverage?quote_asset=USDT&chunk_size=1")
    assert first.status_code == 200
    payload = first.json()
    assert payload["coverage"]["processed_symbols"] == 1
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["candidate_selection_allowed"] is False

    second = client.get(
        "/api/v1/research/phase-1/enrichment/coverage",
        params={"quote_asset": "USDT", "run_id": payload["run_id"], "offset": 1, "chunk_size": 1},
    )
    assert second.status_code == 200
    second_payload = second.json()
    assert second_payload["coverage"]["processed_symbols"] == 2
    assert second_payload["coverage"]["required_evidence_complete_symbols"] == 2
    assert second_payload["phase_status"] == "COMPLETED"
    assert second_payload["final_ranking_allowed"] is False


def test_phase_one_futures_runs_both_contract_families(monkeypatch):
    async def fake_scan(provider, *args):
        return {**_scan(), "total_available_contracts": 4, "unique_underlying_count": 3}

    monkeypatch.setattr(main, "scan_futures_markets", fake_scan)
    response = client.get("/api/v1/research/phase-1?mode=futures")
    assert response.status_code == 200
    payload = response.json()
    assert set(payload["coverage_accounting"]) == {"usdm", "coinm"}
    assert payload["phase_status"] == "COMPLETED"
    assert payload["trading_enabled"] is False
    assert payload["freshness"] == "UNKNOWN"


def test_phase_one_is_blocked_when_all_upstream_market_sources_are_unavailable(monkeypatch):
    async def fake_scan(*args):
        return {"status": "FAILED", "error_code": "UPSTREAM_UNAVAILABLE", "error": "blocked"}

    monkeypatch.setattr(main, "scan_spot_markets", fake_scan)
    response = client.get("/api/v1/research/phase-1?mode=spot")
    assert response.status_code == 200
    assert response.json()["phase_status"] == "BLOCKED"
    assert response.json()["coverage_accounting"]["spot"]["error_code"] == "UPSTREAM_UNAVAILABLE"


def test_phase_one_maps_exchange_http_block_to_blocked(monkeypatch):
    async def fake_scan(*args):
        return {"status": "FAILED", "error": "Client error '418 I'm a teapot' for url https://api3.binance.com"}

    monkeypatch.setattr(main, "scan_spot_markets", fake_scan)
    response = client.get("/api/v1/research/phase-1?mode=spot")
    assert response.status_code == 200
    assert response.json()["phase_status"] == "BLOCKED"


def test_phase_one_enrichment_adds_descriptive_market_cap_without_opening_gate(monkeypatch):
    class FakeSpotProvider:
        async def order_book(self, symbol, limit):
            return {"lastUpdateId": 1, "bids": [["100", "2"]], "asks": [["101", "2"]]}

        async def klines(self, symbol, interval, limit):
            return [[0, "1", "2", "0.5", "1.5", "10"] for _ in range(limit)]

    class FakeMarketCapProvider:
        async def top_markets(self, per_page, page):
            return [{"symbol": "btc", "market_cap": 123, "market_cap_rank": 1}]

    monkeypatch.setattr(main, "get_spot_provider", lambda: FakeSpotProvider())
    monkeypatch.setattr(main, "coinpaprika_provider", FakeMarketCapProvider())
    monkeypatch.setattr(main, "analyze_order_book", lambda *args: {"status": "COMPLETED"})

    response = client.get("/api/v1/research/phase-1/enrichment?symbols=BTCUSDT")
    assert response.status_code == 200
    payload = response.json()
    assert payload["phase_status"] == "INCOMPLETE"
    assert payload["enrichment_status"] == "COMPLETED"
    assert payload["results"][0]["market_cap_evidence"] == {
        "status": "AVAILABLE",
        "market_cap_usd": 123,
        "market_cap_rank": 1,
        "asset": "BTC",
        "source": "CoinPaprika public API fallback",
        "error": None,
    }
