import asyncio

import httpx

from app import main


class _FakeProvider:
    cache_ttl_seconds = 90

    async def top_markets(self, per_page=25, page=1):
        return [{"id": "bitcoin", "symbol": "btc", "name": "Bitcoin", "current_price": 1}]


def test_global_snapshot_labels_source_and_limits(monkeypatch):
    monkeypatch.setattr(main, "get_coingecko_provider", lambda: _FakeProvider())

    result = asyncio.run(main.global_market_snapshot(per_page=3, page=1))

    assert result["status"] == "OK"
    assert result["source"] == "CoinGecko public API"
    assert result["cache_ttl_seconds"] == 90
    assert result["items"][0]["id"] == "bitcoin"
    assert result["limitations"]


def test_global_snapshot_maps_upstream_429_to_retryable_http_error(monkeypatch):
    class _RateLimitedProvider:
        cache_ttl_seconds = 90

        async def top_markets(self, per_page=25, page=1):
            response = httpx.Response(429, headers={"retry-after": "30"})
            raise httpx.HTTPStatusError("rate limited", request=httpx.Request("GET", "https://example.test"), response=response)

    monkeypatch.setattr(main, "get_coingecko_provider", lambda: _RateLimitedProvider())
    class _UnavailableFallback:
        async def top_markets(self, per_page=25, page=1):
            raise RuntimeError("fallback unavailable")
    monkeypatch.setattr(main, "coinpaprika_provider", _UnavailableFallback())

    try:
        asyncio.run(main.global_market_snapshot(per_page=3, page=1))
    except Exception as exc:
        assert exc.status_code == 429
        assert exc.headers["Retry-After"] == "30"
        assert "PUBLIC_SNAPSHOT_RATE_LIMITED" in str(exc.detail)
    else:
        raise AssertionError("Expected a retryable HTTP 429")


def test_global_snapshot_uses_coinpaprika_when_coingecko_is_rate_limited(monkeypatch):
    class _RateLimitedProvider:
        async def top_markets(self, per_page=25, page=1):
            response = httpx.Response(429, request=httpx.Request("GET", "https://example.test"))
            raise httpx.HTTPStatusError("rate limited", request=response.request, response=response)

    class _FallbackProvider:
        async def top_markets(self, per_page=25, page=1):
            return [{"id": "btc-bitcoin", "symbol": "btc"}]

    monkeypatch.setattr(main, "get_coingecko_provider", lambda: _RateLimitedProvider())
    monkeypatch.setattr(main, "coinpaprika_provider", _FallbackProvider())
    result = asyncio.run(main.global_market_snapshot(per_page=3, page=1))
    assert result["source"] == "CoinPaprika public API fallback"
    assert result["items"][0]["id"] == "btc-bitcoin"
