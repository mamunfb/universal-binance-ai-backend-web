from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def assess_block_timestamp(
    timestamp_seconds: int | None,
    *,
    now_seconds: int | None = None,
) -> dict[str, Any]:
    """Report age only from the chain block timestamp, never from retrieval time."""
    if timestamp_seconds is None:
        return {
            "status": "UNKNOWN",
            "age_seconds": None,
            "future_skew_seconds": None,
            "timestamp_utc": None,
            "note": "The RPC did not return a block timestamp; freshness is unknown.",
        }
    now = int(now_seconds if now_seconds is not None else datetime.now(timezone.utc).timestamp())
    timestamp = int(timestamp_seconds)
    if timestamp > now:
        return {
            "status": "FUTURE_TIMESTAMP",
            "age_seconds": None,
            "future_skew_seconds": timestamp - now,
            "timestamp_utc": datetime.fromtimestamp(timestamp, timezone.utc).isoformat(),
            "note": "The RPC block timestamp is ahead of API response time; age is withheld.",
        }
    return {
        "status": "MEASURED",
        "age_seconds": now - timestamp,
        "future_skew_seconds": 0,
        "timestamp_utc": datetime.fromtimestamp(timestamp, timezone.utc).isoformat(),
        "note": "Age is measured from the RPC-provided chain block timestamp.",
    }
