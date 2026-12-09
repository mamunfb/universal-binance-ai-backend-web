import time
from typing import Any

import httpx


class CoinGeckoPublicProvider:
    """Low-frequency public market snapshot client.

    This is intentionally separate from Binance Spot/Futures providers. It does
    not expose exchange-specific order books, contracts, or derivatives data.
    """

    base_url = "https://api.coingecko.com/api/v3"

    def __init__(self, timeout_seconds: float = 15.0, cache_ttl_seconds: int = 90) -> None:
        self.timeout_seconds = timeout_seconds
        self.cache_ttl_seconds = max(0, cache_ttl_seconds)
        self._cache: dict[tuple[int, int], tuple[float, list[dict[str, Any]]]] = {}

    async def top_markets(self, per_page: int = 25, page: int = 1) -> list[dict[str, Any]]:
        if not 1 <= per_page <= 100:
            raise ValueError("per_page must be between 1 and 100")
        if page < 1:
            raise ValueError("page must be at least 1")
        cache_key = (per_page, page)
        cached = self._cache.get(cache_key)
        if cached is not None and time.monotonic() - cached[0] < self.cache_ttl_seconds:
            return cached[1]
        params = {
            "vs_currency": "usd",
            "order": "market_cap_desc",
            "per_page": per_page,
            "page": page,
            "sparkline": "false",
        }
        timeout = httpx.Timeout(self.timeout_seconds)
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers={"User-Agent": "universal-binance-ai-backend/0.1.0"},
        ) as client:
            response = await client.get("/coins/markets", params=params)
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise ValueError("Unexpected CoinGecko markets response")
        self._cache[cache_key] = (time.monotonic(), data)
        return data
