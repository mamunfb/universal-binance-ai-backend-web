
### 2026-12-10 08:47 BST — Market-confluence reference-candle freshness added
- Commit: Pending; market-confluence history freshness change is prepared for the next commit.
- Deployment: Not deployed yet.
- Tests: Targeted market-confluence/performance/signal-performance tests passed `41`; full suite passed `624`; Python compilation and `git diff --check` passed.
- Evidence checked: `GET /api/v1/history/market-confluence/{market}/{symbol}` now reports `source_freshness` only from persisted `reference_close_time_ms`, the Binance reference candle close timestamp. `analyzed_at_ms` is not used as provider freshness. Snapshots without a reference candle remain `UNKNOWN`.
- Remaining limitation: Market-confluence snapshots are local analysis records, and the freshness field measures the latest available reference candle timestamp only. Signal-performance outcomes remain separate because outcome candle close time describes validation data rather than current signal-source freshness. Authenticated owner Spot/Futures smoke tests still require the existing owner browser session.
- Next step: Commit and push this audit, verify the Render deployment reaches `Live`, then repeat public health/auth boundary checks. Continue with another explicit provider-timestamp gap only, or run authenticated Spot/Futures smoke tests when the existing owner session is available.
