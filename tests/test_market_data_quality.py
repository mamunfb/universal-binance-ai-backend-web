from app.services.historical_klines import HistoricalKlineStore
from app.services.market_data_quality import MarketDataQualityEngine


def candle(open_time, interval_ms=60_000):
    return [
        open_time, "100", "105", "99", "101", "10",
        open_time + interval_ms - 1, "1000", 25, "4", "400", "0",
    ]


def engine(tmp_path):
    return MarketDataQualityEngine(*[
        str(tmp_path / name) for name in (
            "klines.sqlite3", "funding.sqlite3", "oi.sqlite3",
            "ratios.sqlite3", "trades.sqlite3", "book.sqlite3",
        )
    ])


def test_quality_reports_no_data_without_claiming_health(tmp_path):
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1m", lookback_hours=1, now_ms=1_700_000_100_000
    )
    assert result["status"] == "COMPLETED"
    assert result["sources"]["historical_klines"]["status"] == "NO_DATA"
    assert result["sources"]["aggregate_trades"]["status"] == "NO_DATA"
    assert result["sources"]["order_book_samples"]["continuity"] == "NOT_MEASURABLE"


def test_quality_detects_recent_candle_gaps_and_freshness(tmp_path):
    db = str(tmp_path / "klines.sqlite3")
    store = HistoricalKlineStore(db)
    start = 1_700_000_040_000
    store.save_klines("SPOT", "BTCUSDT", "1m", [
        candle(start), candle(start + 2 * 60_000),
    ])
    now = start + 3 * 60_000
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1m", lookback_hours=1, now_ms=now
    )
    source = result["sources"]["historical_klines"]
    assert source["freshness"] == "FRESH"
    assert source["status"] == "DEGRADED"
    assert source["coverage"]["coverage"]["missing_candle_count"] > 0


def test_quality_marks_old_candles_stale(tmp_path):
    db = str(tmp_path / "klines.sqlite3")
    store = HistoricalKlineStore(db)
    start = 1_700_000_040_000
    store.save_klines("SPOT", "BTCUSDT", "1m", [candle(start)])
    now = start + 10 * 60_000
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1m", lookback_hours=1, now_ms=now
    )
    source = result["sources"]["historical_klines"]
    assert source["freshness"] == "STALE"
    assert source["status"] == "STALE"


def test_stream_freshness_does_not_claim_gap_free_continuity(tmp_path):
    from app.services.aggregate_trade_stream import AggregateTradeStore
    db = str(tmp_path / "trades.sqlite3")
    store = AggregateTradeStore(db)
    store.insert({
        "market": "SPOT", "symbol": "BTCUSDT", "trade_id": 1,
        "event_time_ms": 1_700_000_000_000, "trade_time_ms": 1_700_000_000_000,
        "price": 100.0, "quantity": 1.0, "notional": 100.0,
        "buyer_is_maker": False, "aggressor_side": "BUY", "raw_json": "{}",
    })
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1h", lookback_hours=24, now_ms=1_700_000_001_000
    )
    source = result["sources"]["aggregate_trades"]
    assert source["status"] == "NOT_MEASURABLE"
    assert source["freshness"] == "FRESH"
    assert source["continuity"] == "NOT_MEASURABLE"


def test_order_book_freshness_falls_back_to_transaction_timestamp(tmp_path):
    from app.services.order_book_stream import OrderBookHistoryStore
    db = str(tmp_path / "book.sqlite3")
    store = OrderBookHistoryStore(db)
    store.insert({
        "market": "SPOT", "symbol": "BTCUSDT", "event_time_ms": None,
        "transaction_time_ms": 1_700_000_000_000, "update_id": 10,
        "sampled_at": "2023-11-14T22:13:20+00:00", "best_bid": 100.0,
        "best_ask": 101.0, "mid_price": 100.5, "spread_bps": 99.5,
        "bid_notional": 1000.0, "ask_notional": 1010.0,
        "depth_imbalance": -0.004975, "bids": [[100.0, 10.0]],
        "asks": [[101.0, 10.0]],
    })
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1h", lookback_hours=1,
        now_ms=1_700_000_001_000,
    )
    source = result["sources"]["order_book_samples"]
    assert source["freshness"] == "FRESH"
    assert source["latest_event_time_ms"] == 1_700_000_000_000
    assert source["latest_timestamp_source"] == "event_time_ms_or_transaction_time_ms"


def test_database_schema_error_is_unknown_not_no_data(tmp_path):
    broken_db = tmp_path / "broken.sqlite3"
    broken_db.write_text("not a sqlite database")
    result = MarketDataQualityEngine(
        str(broken_db), str(tmp_path / "funding.sqlite3"),
        str(tmp_path / "oi.sqlite3"), str(tmp_path / "ratios.sqlite3"),
        str(tmp_path / "trades.sqlite3"), str(tmp_path / "book.sqlite3"),
    ).inspect("SPOT", "BTCUSDT", "1m", lookback_hours=1, now_ms=1_700_000_100_000)
    assert result["sources"]["historical_klines"]["status"] == "UNKNOWN"
    assert result["sources"]["historical_klines"]["freshness"] == "UNKNOWN"

def test_current_open_candle_is_in_progress_not_stale(tmp_path):
    db = str(tmp_path / "klines.sqlite3")
    store = HistoricalKlineStore(db)
    start = 1_700_000_040_000
    store.save_klines("SPOT", "BTCUSDT", "1m", [candle(start)])
    now = start + 30_000
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1m", lookback_hours=1, now_ms=now
    )
    source = result["sources"]["historical_klines"]
    assert source["freshness"] == "IN_PROGRESS"
    assert source["status"] == "DEGRADED"
    assert source["time_until_close_ms"] == 29_999

def test_in_progress_candle_never_reports_healthy(tmp_path):
    db = str(tmp_path / "klines.sqlite3")
    store = HistoricalKlineStore(db)
    start = 1_700_000_040_000
    store.save_klines("SPOT", "BTCUSDT", "1m", [candle(start)])
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1m",
        lookback_hours=1, now_ms=start + 30_000,
    )
    source = result["sources"]["historical_klines"]
    assert source["latest_candle_finality"] == "NOT_CONFIRMED"
    assert source["status"] != "HEALTHY"


def test_healthy_requires_closed_candle_and_complete_window(tmp_path):
    db = str(tmp_path / "klines.sqlite3")
    store = HistoricalKlineStore(db)
    start = 1_700_000_040_000
    store.save_klines("SPOT", "BTCUSDT", "1m", [
        candle(start + offset * 60_000) for offset in range(61)
    ])
    now = start + 61 * 60_000
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1m",
        lookback_hours=1, now_ms=now,
    )
    source = result["sources"]["historical_klines"]
    assert source["freshness"] == "FRESH"
    assert source["latest_candle_finality"] == "CLOSE_TIME_PASSED"
    assert source["status"] == "HEALTHY"
    assert source["coverage"]["coverage"]["missing_candle_count"] == 0

def test_open_interest_fallback_period_is_reported_truthfully(tmp_path):
    from app.services.open_interest import OpenInterestStore
    db = str(tmp_path / "oi.sqlite3")
    store = OpenInterestStore(db)
    store.save("USD_M", "BTCUSDT", "1h", [{
        "symbol": "BTCUSDT", "timestamp": 1_700_000_000_000,
        "sumOpenInterest": "10", "sumOpenInterestValue": "100000",
    }])
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1m", lookback_hours=1,
        now_ms=1_700_000_001_000,
    )
    assert result["sources"]["open_interest"]["period"] == "1h"
    assert result["sources"]["open_interest"]["freshness"] == "FRESH"

def test_future_stream_timestamp_is_flagged_without_negative_age(tmp_path):
    from app.services.aggregate_trade_stream import AggregateTradeStore
    db = str(tmp_path / "trades.sqlite3")
    store = AggregateTradeStore(db)
    now = 1_700_000_000_000
    future = now + 12_345
    store.insert({
        "market": "SPOT", "symbol": "BTCUSDT", "trade_id": 2,
        "event_time_ms": future, "trade_time_ms": future,
        "price": 100.0, "quantity": 1.0, "notional": 100.0,
        "buyer_is_maker": False, "aggressor_side": "BUY", "raw_json": "{}",
    })
    result = engine(tmp_path).inspect(
        "SPOT", "BTCUSDT", "1h", lookback_hours=1, now_ms=now,
    )
    source = result["sources"]["aggregate_trades"]
    assert source["freshness"] == "FUTURE_TIMESTAMP"
    assert source["age_ms"] is None
    assert source["future_skew_ms"] == 12_345
