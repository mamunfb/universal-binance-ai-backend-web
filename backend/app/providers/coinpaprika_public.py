from __future__ import annotations

from typing import Any

import httpx


class CoinPaprikaPublicProvider:
    """Bounded keyless public market snapshot fallback."""

    base_url = "https://api.coinpaprika.com/v1"

    def __init__(self, timeout_seconds: float = 15.0) -> None:
        self.timeout_seconds = timeout_seconds

    async def top_markets(self, per_page: int = 25, page: int = 1) -> list[dict[str, Any]]:
        if not 1 <= per_page <= 100:
            raise ValueError("per_page must be between 1 and 100")
        if page < 1:
            raise ValueError("page must be at least 1")
        params = {"start": (page - 1) * per_page + 1, "limit": per_page}
        timeout = httpx.Timeout(self.timeout_seconds)
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers={"User-Agent": "universal-binance-ai-backend/0.1.0"},
        ) as client:
            response = await client.get("/tickers", params=params)
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise ValueError("Unexpected CoinPaprika tickers response")
        normalized: list[dict[str, Any]] = []
        for item in data:
            usd = item.get("quotes", {}).get("USD", {})
            normalized.append({
                "id": item.get("id"),
                "symbol": str(item.get("symbol") or "").lower(),
                "name": item.get("name"),
                "image": None,
                "current_price": usd.get("price"),
                "market_cap": usd.get("market_cap"),
                "market_cap_rank": item.get("rank"),
                "total_volume": usd.get("volume_24h"),
                "price_change_percentage_24h": usd.get("percent_change_24h"),
                "last_updated": item.get("last_updated"),
            })
        return normalized
