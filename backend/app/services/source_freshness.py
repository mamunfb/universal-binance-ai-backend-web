from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable


DEFAULT_STALE_AFTER_MS = 5 * 60 * 1000


def assess_exchange_event_freshness(
    rows: Iterable[dict[str, Any]],
    *,
    now_ms: int | None = None,
    stale_after_ms: int = DEFAULT_STALE_AFTER_MS,
) -> dict[str, Any]:
    """Assess freshness only from exchange-provided event/close timestamps."""
    now = int(now_ms if now_ms is not None else datetime.now(timezone.utc).timestamp() * 1000)
    timestamps = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        for key in ("closeTime", "eventTime", "close_time", "event_time"):
            value = row.get(key)
            try:
                timestamp = int(float(value)) if value is not None else None
            except (TypeError, ValueError, OverflowError):
                timestamp = None
            if timestamp is not None and timestamp >= 0:
                timestamps.append(timestamp)
                break
    if not timestamps:
        return {
            "status": "UNKNOWN",
            "latest_exchange_event_time_ms": None,
            "latest_exchange_event_time_utc": None,
            "age_ms": None,
            "stale_after_ms": stale_after_ms,
            "note": "No exchange event or close timestamp was returned; retrieval time is not freshness.",
        }
    latest = max(timestamps)
    if latest > now:
        status = "FUTURE_TIMESTAMP"
        age_ms = None
    else:
        age_ms = now - latest
        status = "STALE" if age_ms > stale_after_ms else "FRESH"
    return {
        "status": status,
        "latest_exchange_event_time_ms": latest,
        "latest_exchange_event_time_utc": datetime.fromtimestamp(latest / 1000, timezone.utc).isoformat(),
        "age_ms": age_ms,
        "stale_after_ms": stale_after_ms,
        "note": "Age is measured from the latest exchange-provided event or close timestamp.",
    }


def assess_timestamp_freshness(
    rows: Iterable[dict[str, Any]],
    *,
    timestamp_keys: tuple[str, ...],
    now_ms: int | None = None,
    stale_after_ms: int = DEFAULT_STALE_AFTER_MS,
    timestamp_label: str = "source timestamp",
) -> dict[str, Any]:
    """Assess freshness from provider timestamps, never from retrieval time."""
    now = int(now_ms if now_ms is not None else datetime.now(timezone.utc).timestamp() * 1000)
    timestamps: list[int] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        for key in timestamp_keys:
            value = row.get(key)
            try:
                timestamp = int(float(value)) if value is not None else None
            except (TypeError, ValueError, OverflowError):
                timestamp = None
            if timestamp is not None and timestamp >= 0:
                timestamps.append(timestamp)
                break
    if not timestamps:
        return {
            "status": "UNKNOWN",
            "latest_source_timestamp_ms": None,
            "latest_source_timestamp_utc": None,
            "age_ms": None,
            "stale_after_ms": stale_after_ms,
            "timestamp_keys": list(timestamp_keys),
            "note": f"No provider {timestamp_label} was returned; retrieval time is not freshness.",
        }
    latest = max(timestamps)
    if latest > now:
        status, age_ms = "FUTURE_TIMESTAMP", None
    else:
        age_ms = now - latest
        status = "STALE" if age_ms > stale_after_ms else "FRESH"
    return {
        "status": status,
        "latest_source_timestamp_ms": latest,
        "latest_source_timestamp_utc": datetime.fromtimestamp(latest / 1000, timezone.utc).isoformat(),
        "age_ms": age_ms,
        "stale_after_ms": stale_after_ms,
        "timestamp_keys": list(timestamp_keys),
        "note": f"Age is measured from the latest provider {timestamp_label}.",
    }
