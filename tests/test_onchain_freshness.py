from app.services.onchain_freshness import assess_block_timestamp


def test_block_timestamp_reports_measured_age_from_chain_time():
    result = assess_block_timestamp(1_999_700, now_seconds=2_000_000)
    assert result["status"] == "MEASURED"
    assert result["age_seconds"] == 300
    assert result["future_skew_seconds"] == 0


def test_block_timestamp_is_unknown_when_rpc_omits_metadata():
    result = assess_block_timestamp(None, now_seconds=2_000_000)
    assert result["status"] == "UNKNOWN"
    assert result["age_seconds"] is None


def test_future_block_timestamp_withholds_negative_age():
    result = assess_block_timestamp(2_000_100, now_seconds=2_000_000)
    assert result["status"] == "FUTURE_TIMESTAMP"
    assert result["age_seconds"] is None
    assert result["future_skew_seconds"] == 100
