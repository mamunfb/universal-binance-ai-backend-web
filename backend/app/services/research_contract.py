from __future__ import annotations

from typing import Any


PHASE_NAMES = (
    "Complete market scanner",
    "Global crypto news intelligence",
    "News verification and catalyst analysis",
    "Initial candidate filtering",
    "Bitcoin and global market analysis",
    "Deep technical analysis",
    "Liquidity and market microstructure analysis",
    "On-chain intelligence analysis",
    "Tokenomics and fundamental analysis",
    "Whale and smart-money tracking",
    "Exchange fund-flow analysis",
    "Market manipulation detection",
    "Multi-timeframe confirmation",
    "Historical performance validation",
    "AI probability and forecasting",
    "Risk management and conditional trade timing",
    "Final candidate selection and ranking",
    "Independent red-team review",
    "Final signal audit and entry-window validation",
    "Final professional report and decision",
)


def _phase_metadata() -> list[dict[str, Any]]:
    return [
        {
            "number": number,
            "name": name,
            "status": "NOT_STARTED",
            "allowed_statuses": ["NOT_STARTED", "RUNNING", "COMPLETED", "INCOMPLETE", "FAILED", "BLOCKED"],
        }
        for number, name in enumerate(PHASE_NAMES, start=1)
    ]


def research_modes() -> dict[str, Any]:
    """Return the user-visible contract for the two research modes."""
    return {
        "status": "OK",
        "research_only": True,
        "trading_enabled": False,
        "default_timezone": "Asia/Dhaka",
        "timezone_label": "Bangladesh Standard Time (UTC+6)",
        "final_decisions": ["BUY", "WAIT", "NO TRADE"],
        "phase_statuses": ["COMPLETED", "INCOMPLETE", "FAILED", "BLOCKED"],
        "modes": [
            {
                "id": "spot",
                "label": "Spot Research",
                "primary_market": "Binance Spot",
                "directions": ["LONG"],
                "futures_role": "Optional read-only sentiment context only",
                "risk_rules": [
                    "No leverage, margin, borrowing, or short positions",
                    "Use the most liquid primary quote pair per unique asset",
                    "Include fees, slippage, symbol filters, and order-book liquidity",
                ],
            },
            {
                "id": "futures",
                "label": "Futures Research",
                "primary_market": "Binance USDⓈ-M Futures",
                "supported_markets": ["USD_M", "COIN_M"],
                "directions": ["LONG", "SHORT"],
                "spot_role": "Reference data and spot-futures basis only",
                "risk_rules": [
                    "Disclose contract type, margin asset, funding, leverage, and liquidation assumptions",
                    "Derive position size from risk and entry-stop distance",
                    "Reject plans when fees, slippage, or funding damage risk/reward",
                ],
            },
        ],
        "phases": _phase_metadata(),
    }
