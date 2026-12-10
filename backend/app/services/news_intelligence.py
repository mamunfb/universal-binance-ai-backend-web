from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.providers.news_rss import RSSNewsProvider, map_news_to_symbols, normalize_news_item
from app.services.news_verification import verify_news_items


def _within_window(item: dict[str, Any], cutoff: datetime) -> bool:
    published = item.get("published_at")
    if not published:
        return True
    try:
        parsed = datetime.fromisoformat(published.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed >= cutoff
    except (TypeError, ValueError):
        return True


def _publication_freshness(items: list[dict[str, Any]], stale_after_hours: int) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    published: list[datetime] = []
    for item in items:
        value = item.get("published_at")
        if not value:
            continue
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            published.append(parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc))
        except (TypeError, ValueError):
            continue
    stale_after_ms = stale_after_hours * 60 * 60 * 1000
    if not published:
        return {
            "status": "UNKNOWN", "latest_published_at": None, "age_ms": None,
            "stale_after_ms": stale_after_ms,
            "note": "No valid publication timestamp was returned; retrieval time is not news freshness.",
        }
    latest = max(published)
    age_ms = max(0, int((now - latest).total_seconds() * 1000))
    return {
        "status": "STALE" if age_ms > stale_after_ms else "FRESH",
        "latest_published_at": latest.isoformat(), "age_ms": age_ms,
        "stale_after_ms": stale_after_ms,
        "note": "Age is measured from the latest valid publisher publication timestamp.",
    }


async def collect_news_intelligence(
    provider: RSSNewsProvider,
    sources: list[dict[str, str]],
    symbols: list[str],
    hours: int = 72,
    limit: int = 100,
    primary_domains: set[str] | None = None,
    independent_domains: set[str] | None = None,
    stale_after_hours: int = 168,
) -> dict[str, Any]:
    fetched = await provider.collect(sources)
    normalized = [normalize_news_item(item) for item in fetched["items"]]
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    fresh = [item for item in normalized if _within_window(item, cutoff)]
    # URL fingerprints remove exact duplicate links across feeds; no semantic deduplication claimed.
    unique: dict[str, dict[str, Any]] = {}
    for item in fresh:
        unique.setdefault(item["id"], item)
    mapped = map_news_to_symbols(list(unique.values()), symbols)
    verified = verify_news_items(
        mapped,
        primary_domains=primary_domains or set(),
        independent_domains=independent_domains or set(),
        stale_after_hours=stale_after_hours,
    )
    verified.sort(key=lambda item: item.get("published_at") or "", reverse=True)
    status = "COMPLETED" if sources and fetched["failed_sources"] == 0 else (
        "INCOMPLETE" if sources else "BLOCKED"
    )
    return {
        "status": status,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "window_hours": hours,
        "configured_source_count": len(sources),
        "successful_source_count": fetched["successful_sources"],
        "failed_source_count": fetched["failed_sources"],
        "failure_details": fetched["failures"],
        "raw_item_count": len(fetched["items"]),
        "unique_url_count": len(unique),
        "returned_count": min(len(verified), limit),
        "verification_status_counts": {
            label: sum(1 for item in verified if item["verification_status"] == label)
            for label in ("CONFIRMED", "PARTIALLY_CONFIRMED", "UNVERIFIED", "EXPIRED", "FALSE")
        },
        "source_freshness": _publication_freshness(verified, stale_after_hours),
        "items": verified[:limit],
        "verification_policy": (
            "CONFIRMED means a configured primary-domain item has a similar-title candidate "
            "from a configured independent domain. It is an automated corroboration signal, "
            "not proof of factual truth. FALSE is never assigned automatically."
        ),
        "coverage_warning": (
            "Only configured RSS/Atom feeds were queried. This is not a complete global news scan. "
            "Exact URL duplicates are removed; semantic duplicates are not."
        ),
    }
