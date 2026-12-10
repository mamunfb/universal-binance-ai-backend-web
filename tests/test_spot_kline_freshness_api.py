from fastapi.testclient import TestClient

from app import main
from app.main import app


client = TestClient(app)


class FakeSpotProvider:
    async def klines(self, symbol, interval="1h", limit=500):
        return [[1_999_600_000, "100", "101", "99", "100.5", "10", 1_999_700_000]]


def test_spot_klines_reports_close_timestamp_freshness(monkeypatch):
    monkeypatch.setattr(main, "get_spot_provider", lambda: FakeSpotProvider())
    response = client.get("/api/v1/markets/spot/klines/BTCUSDT")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source_freshness"]["status"] == "STALE"
    assert payload["source_freshness"]["latest_source_timestamp_ms"] == 1_999_700_000
