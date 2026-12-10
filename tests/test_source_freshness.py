from app.services.source_freshness import assess_exchange_event_freshness


def test_exchange_freshness_uses_latest_close_time_and_reports_age():
    result = assess_exchange_event_freshness(
        [{"symbol": "BTCUSDT", "closeTime": 1_999_700}],
        now_ms=2_000_000,
        stale_after_ms=500,
    )
    assert result["status"] == "FRESH"
    assert result["latest_exchange_event_time_ms"] == 1_999_700
    assert result["age_ms"] == 300


def test_exchange_freshness_is_unknown_without_exchange_timestamp():
    result = assess_exchange_event_freshness([{"symbol": "BTCUSDT", "lastPrice": "1"}], now_ms=2_000_000)
    assert result["status"] == "UNKNOWN"
    assert result["age_ms"] is None
