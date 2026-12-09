import pytest

from app.providers.coingecko_public import CoinGeckoPublicProvider


class _Response:
    def raise_for_status(self):
        return None

    def json(self):
        return [{"id": "bitcoin", "symbol": "btc", "current_price": 1}]


class _Client:
    calls = 0

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def get(self, *args, **kwargs):
        type(self).calls += 1
        return _Response()


@pytest.mark.asyncio
async def test_top_markets_uses_bounded_cache(monkeypatch):
    import app.providers.coingecko_public as module

    _Client.calls = 0
    monkeypatch.setattr(module.httpx, "AsyncClient", _Client)
    provider = CoinGeckoPublicProvider(cache_ttl_seconds=90)

    first = await provider.top_markets(per_page=3)
    second = await provider.top_markets(per_page=3)

    assert first == second
    assert _Client.calls == 1
