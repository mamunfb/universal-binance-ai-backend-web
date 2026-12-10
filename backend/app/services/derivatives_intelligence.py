import asyncio
import math
from datetime import datetime, timezone
from typing import Any

from app.providers.binance_futures import BinanceFuturesProvider
from app.services.source_freshness import assess_timestamp_freshness


_PERIOD_MS = {
    "5m": 300_000, "15m": 900_000, "30m": 1_800_000, "1h": 3_600_000,
    "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
    "12h": 43_200_000, "1d": 86_400_000,
}


def _float(value: Any) -> float | None:
    try:
        if isinstance(value, bool):
            return None
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def summarize_order_book(book: dict[str, Any], levels: int = 20) -> dict[str, Any]:
    raw_bids = book.get("bids", [])
    raw_asks = book.get("asks", [])
    bids = raw_bids[:levels] if isinstance(raw_bids, list) else []
    asks = raw_asks[:levels] if isinstance(raw_asks, list) else []
    parsed_bids = [
        (_float(row[0]), _float(row[1]))
        for row in bids if isinstance(row, (list, tuple)) and len(row) >= 2
    ]
    parsed_asks = [
        (_float(row[0]), _float(row[1]))
        for row in asks if isinstance(row, (list, tuple)) and len(row) >= 2
    ]
    parsed_bids = [(p, q) for p, q in parsed_bids if p is not None and q is not None and p > 0 and q > 0]
    parsed_asks = [(p, q) for p, q in parsed_asks if p is not None and q is not None and p > 0 and q > 0]

    if not parsed_bids or not parsed_asks:
        return {
            "status": "INCOMPLETE",
            "levels_requested": levels,
            "bid_levels_received": len(parsed_bids),
            "ask_levels_received": len(parsed_asks),
            "best_bid": None,
            "best_ask": None,
            "spread": None,
            "spread_bps": None,
            "bid_notional": None,
            "ask_notional": None,
            "depth_imbalance": None,
            "note": "Insufficient valid bid/ask levels",
        }

    best_bid = parsed_bids[0][0]
    best_ask = parsed_asks[0][0]
    midpoint = (best_bid + best_ask) / 2 if best_bid + best_ask else None
    spread = best_ask - best_bid
    if best_ask <= best_bid:
        return {
            "status": "INCOMPLETE",
            "levels_requested": levels,
            "bid_levels_received": len(parsed_bids),
            "ask_levels_received": len(parsed_asks),
            "best_bid": best_bid,
            "best_ask": best_ask,
            "spread": None,
            "spread_bps": None,
            "bid_notional": None,
            "ask_notional": None,
            "depth_imbalance": None,
            "note": "Invalid or crossed order book; spread and depth metrics withheld.",
        }
    bid_notional = sum(price * quantity for price, quantity in parsed_bids)
    ask_notional = sum(price * quantity for price, quantity in parsed_asks)
    total = bid_notional + ask_notional

    return {
        "status": "COMPLETED",
        "levels_requested": levels,
        "bid_levels_received": len(parsed_bids),
        "ask_levels_received": len(parsed_asks),
        "best_bid": best_bid,
        "best_ask": best_ask,
        "mid_price": midpoint,
        "spread": spread,
        "spread_bps": (spread / midpoint * 10000) if midpoint else None,
        "bid_notional": bid_notional,
        "ask_notional": ask_notional,
        "depth_imbalance": ((bid_notional - ask_notional) / total) if total else None,
        "note": (
            "Snapshot only; visible depth excludes some order types and can change rapidly. "
            "Depth imbalance is not proof of buying or selling intent."
        ),
    }


async def _capture(name: str, awaitable: Any) -> dict[str, Any]:
    try:
        return {"status": "COMPLETED", "data": await awaitable}
    except Exception as exc:
        return {"status": "FAILED", "error": "UPSTREAM_UNAVAILABLE",
                "error_type": type(exc).__name__}


async def get_derivatives_intelligence(
    provider: BinanceFuturesProvider,
    symbol: str,
    period: str = "1h",
    history_limit: int = 30,
    order_book_limit: int = 100,
) -> dict[str, Any]:
    symbol = symbol.upper()
    if provider.market != "USD_M":
        raise ValueError("Derivatives intelligence currently supports USD_M only")

    tasks = {
        "funding_rate_history": provider.funding_rate(symbol, min(history_limit, 100)),
        "open_interest": provider.open_interest(symbol),
        "open_interest_history": provider.open_interest_history(
            symbol, period, min(history_limit, 500)
        ),
        "global_long_short_account_ratio": provider.global_long_short_ratio(
            symbol, period, min(history_limit, 500)
        ),
        "taker_buy_sell_ratio": provider.taker_long_short_ratio(
            symbol, period, min(history_limit, 500)
        ),
        "order_book": provider.order_book(symbol, order_book_limit),
    }
    names = list(tasks)
    values = await asyncio.gather(
        *[_capture(name, task) for name, task in tasks.items()]
    )
    sections = dict(zip(names, values))

    book_section = sections.get("order_book", {})
    if book_section.get("status") == "COMPLETED":
        book_data = book_section.pop("data")
        book_summary = summarize_order_book(book_data, levels=min(order_book_limit, 1000))
        sections["order_book"] = {
            "status": book_summary["status"],
            "data": book_summary,
            "last_update_id": book_data.get("lastUpdateId"),
            "event_time": book_data.get("E"),
            "transaction_time": book_data.get("T"),
        }

    freshness_specs = {
        "funding_rate_history": (("fundingTime",), 24 * 3_600_000, "funding timestamp"),
        "open_interest": (("time", "timestamp"), 5 * 60_000, "open-interest timestamp"),
        "open_interest_history": (("timestamp",), 3 * _PERIOD_MS[period], "open-interest history timestamp"),
        "global_long_short_account_ratio": (("timestamp",), 3 * _PERIOD_MS[period], "account-ratio timestamp"),
        "taker_buy_sell_ratio": (("timestamp",), 3 * _PERIOD_MS[period], "taker-ratio timestamp"),
        "order_book": (("event_time", "transaction_time", "E", "T"), 5 * 60_000, "order-book event timestamp"),
    }
    for name, (timestamp_keys, stale_after_ms, timestamp_label) in freshness_specs.items():
        section = sections.get(name)
        if not isinstance(section, dict) or section.get("status") != "COMPLETED":
            continue
        data = section.get("data")
        rows = data if isinstance(data, list) else [data] if isinstance(data, dict) else []
        if name == "order_book":
            rows = [section]
        section["source_freshness"] = assess_timestamp_freshness(
            rows, timestamp_keys=timestamp_keys,
            stale_after_ms=stale_after_ms, timestamp_label=timestamp_label,
        )

    failed_sections = [
        name for name, section in sections.items() if section.get("status") != "COMPLETED"
    ]
    return {
        "status": "COMPLETED" if not failed_sections else "INCOMPLETE",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "Binance USD-M Futures public REST API",
        "market": "USD_M",
        "symbol": symbol,
        "period": period,
        "failed_sections": failed_sections,
        "freshness_by_section": {
            name: section.get("source_freshness", {"status": "UNKNOWN"})
            for name, section in sections.items()
        },
        "sections": sections,
        "interpretation_warnings": [
            "Global long/short account ratio represents account counts, not position size.",
            "Taker buy/sell ratio describes aggressive trade volume, not a guaranteed price direction.",
            "Open interest rising alone does not identify whether new positions are long or short.",
            "Funding rate is a periodic payment metric; positive or negative values are not standalone trade signals.",
            "Order book depth is a point-in-time snapshot and may change or be cancelled.",
        ],
    }
