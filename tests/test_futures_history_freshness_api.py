from fastapi.testclient import TestClient

from app import main
from app.main import app


client = TestClient(app)


class FakeProvider:
    def __init__(self, market):
        self.market = market

    async def premium_index(self, symbol):
        return {"symbol": symbol, "markPrice": "100", "indexPrice": "99", "time": 1_999_700_000}

    async def open_interest_history(self, symbol, period="1h", limit=30, pair=None, contract_type=None):
        return [{
            "symbol": symbol,
            "timestamp": 1_999_700_000,
            "sumOpenInterest": "10",
            "sumOpenInterestValue": "1000",
        }]

    async def open_interest(self, symbol):
        return {"symbol": symbol, "openInterest": "10", "time": 1_999_700_000}

    async def klines(self, symbol, interval="1h", limit=500):
        return [[1_999_600_000, "100", "101", "99", "100.5", "10", 1_999_700_000]]


def test_coin_m_history_reports_source_freshness(monkeypatch):
    monkeypatch.setattr(main, "get_futures_provider", lambda market: FakeProvider(market))
    response = client.get("/api/v1/markets/futures/COIN_M/open-interest-history/BTCUSD_PERP")
    assert response.status_code == 200
    payload = response.json()
    assert payload["market"] == "COIN_M"
    assert payload["source_freshness"]["status"] == "STALE"
    assert payload["source_freshness"]["latest_source_timestamp_ms"] == 1_999_700_000


def test_coin_m_open_interest_snapshot_reports_source_freshness(monkeypatch):
    monkeypatch.setattr(main, "get_futures_provider", lambda market: FakeProvider(market))
    response = client.get("/api/v1/markets/futures/COIN_M/open-interest/BTCUSD_PERP")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source_freshness"]["status"] == "STALE"
    assert payload["source_freshness"]["latest_source_timestamp_ms"] == 1_999_700_000


def test_coin_m_premium_index_reports_provider_timestamp_freshness(monkeypatch):
    monkeypatch.setattr(main, "get_futures_provider", lambda market: FakeProvider(market))
    response = client.get("/api/v1/markets/futures/COIN_M/premium-index/BTCUSD_PERP")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source_freshness"]["status"] == "STALE"
    assert payload["source_freshness"]["latest_source_timestamp_ms"] == 1_999_700_000


def test_usdm_klines_reports_close_timestamp_freshness(monkeypatch):
    monkeypatch.setattr(main, "get_futures_provider", lambda market: FakeProvider(market))
    response = client.get("/api/v1/markets/futures/usdm/klines/BTCUSDT")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source_freshness"]["status"] == "STALE"
    assert payload["source_freshness"]["latest_source_timestamp_ms"] == 1_999_700_000


def test_coin_m_klines_reports_close_timestamp_freshness(monkeypatch):
    monkeypatch.setattr(main, "get_futures_provider", lambda market: FakeProvider(market))
    response = client.get("/api/v1/markets/futures/coinm/klines/BTCUSD_PERP")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source_freshness"]["status"] == "STALE"
    assert payload["source_freshness"]["latest_source_timestamp_ms"] == 1_999_700_000
