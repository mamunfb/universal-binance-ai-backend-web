from app.services.source_freshness import assess_exchange_event_freshness, assess_timestamp_freshness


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


def test_timestamp_freshness_uses_configured_provider_timestamp_keys():
    result = assess_timestamp_freshness(
        [{"timestamp": 1_999_700}], timestamp_keys=("timestamp",),
        now_ms=2_000_000, stale_after_ms=500, timestamp_label="history timestamp",
    )
    assert result["status"] == "FRESH"
    assert result["latest_source_timestamp_ms"] == 1_999_700
    assert result["age_ms"] == 300


def test_timestamp_freshness_is_unknown_without_provider_timestamp():
    result = assess_timestamp_freshness(
        [{"value": "1"}], timestamp_keys=("timestamp",), now_ms=2_000_000,
    )
    assert result["status"] == "UNKNOWN"
    assert result["age_ms"] is None
