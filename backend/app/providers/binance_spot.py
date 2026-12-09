import asyncio
import json
from typing import Any

import httpx


class BinanceSpotProvider:
    """Small async client for Binance Spot public market-data endpoints."""

    _PUBLIC_FALLBACK_BASE_URLS = (
        "https://api1.binance.com",
        "https://api2.binance.com",
        "https://api3.binance.com",
        "https://data-api.binance.vision",
    )

    def __init__(self, base_url: str, timeout_seconds: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.base_urls = [self.base_url]
        if self.base_url == "https://api.binance.com":
            self.base_urls.extend(self._PUBLIC_FALLBACK_BASE_URLS)
        self.timeout_seconds = timeout_seconds

    async def _get(
        self, path: str, params: dict[str, Any] | None = None
    ) -> Any:
        timeout = httpx.Timeout(self.timeout_seconds)
        last_error: Exception | None = None
        for base_url in self.base_urls:
            try:
                async with httpx.AsyncClient(
                    base_url=base_url,
                    timeout=timeout,
                    headers={"User-Agent": "universal-binance-ai-backend/0.1.0"},
                ) as client:
                    response = await client.get(path, params=params)
                    response.raise_for_status()
                    return response.json()
            except httpx.HTTPStatusError as exc:
                last_error = exc
                status_code = exc.response.status_code
                if status_code not in {418, 429, 451, 500, 502, 503, 504}:
                    raise
            except httpx.RequestError as exc:
                last_error = exc

        if last_error is not None:
            raise last_error
        raise RuntimeError("Binance request failed without a response")

    async def price_ticker(self, symbol: str) -> dict[str, Any]:
        if not symbol or not symbol.strip():
            raise ValueError("symbol must not be empty")
        data = await self._get("/api/v3/ticker/price", {"symbol": symbol.upper()})
        if not isinstance(data, dict):
            raise ValueError("Unexpected Binance Spot price ticker response")
        return data

    async def exchange_info(self) -> dict[str, Any]:
        data = await self._get("/api/v3/exchangeInfo")
        if not isinstance(data, dict) or "symbols" not in data:
            raise ValueError("Unexpected Binance exchangeInfo response")
        return data

    async def all_24h_tickers(self, symbols: list[str] | None = None) -> list[dict[str, Any]]:
        if symbols is None:
            data = await self._get("/api/v3/ticker/24hr")
            if not isinstance(data, list):
                raise ValueError("Unexpected Binance 24hr ticker response")
            return data
        requested = [str(symbol).upper() for symbol in symbols if str(symbol).strip()]
        batches = [requested[index:index + 100] for index in range(0, len(requested), 100)]
        responses = await asyncio.gather(*(
            self._get(
                "/api/v3/ticker/24hr",
                {"symbols": json.dumps(batch, separators=(",", ":"))},
            )
            for batch in batches
        ))
        tickers: list[dict[str, Any]] = []
        for data in responses:
            if not isinstance(data, list):
                raise ValueError("Unexpected Binance 24hr ticker response")
            tickers.extend(item for item in data if isinstance(item, dict))
        return tickers


    async def all_book_tickers(self) -> list[dict[str, Any]]:
        """Fetch best bid/ask for all Spot symbols in one public request."""
        data = await self._get("/api/v3/ticker/bookTicker")
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise ValueError("Unexpected Binance Spot book-ticker response")
        return data

    async def order_book(self, symbol: str, limit: int = 100) -> dict[str, Any]:
        if not symbol or not symbol.strip():
            raise ValueError("symbol must not be empty")
        if limit not in {1, 5, 10, 20, 50, 100, 500, 1000, 5000}:
            raise ValueError("Unsupported Spot order book limit")
        data = await self._get("/api/v3/depth", {"symbol": symbol.upper(), "limit": limit})
        if not isinstance(data, dict) or not isinstance(data.get("bids"), list) or not isinstance(data.get("asks"), list):
            raise ValueError("Unexpected Binance Spot order book response")
        return data

    async def klines(
        self, symbol: str, interval: str = "1h", limit: int = 500,
        start_time_ms: int | None = None, end_time_ms: int | None = None,
    ) -> list[list[Any]]:
        if not symbol or not symbol.strip():
            raise ValueError("symbol must not be empty")
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        params: dict[str, Any] = {
            "symbol": symbol.upper(), "interval": interval, "limit": limit,
        }
        if start_time_ms is not None:
            params["startTime"] = start_time_ms
        if end_time_ms is not None:
            params["endTime"] = end_time_ms
        data = await self._get("/api/v3/klines", params)
        if not isinstance(data, list):
            raise ValueError("Unexpected Binance klines response")
        return data
