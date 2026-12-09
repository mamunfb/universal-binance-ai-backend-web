# Master prompt implementation plan

This document translates the Spot and Futures master prompts into an honest, deployable product plan for Universal Binance AI Backend.

## Product boundary

The site will be a research-only system. It will not place, modify, or cancel orders. It will never fabricate market data, news, probabilities, dates, entry times, or prices. Every run can end with `BUY`, `WAIT`, or `NO TRADE`; unavailable evidence produces `INCOMPLETE` or `BLOCKED`, not a successful-looking report.

The system has two analysis modes:

- **Spot mode:** Binance Spot is the trading market. Futures data is optional read-only sentiment context. Only long/spot-buy plans are allowed.
- **Futures mode:** USDⓈ-M is primary, COIN-M is supported where available, and Spot is reference data. Long and short analysis is allowed, with contract, margin, funding, liquidation, and leverage disclosures.

Both modes use the same numbered 20-phase run contract. Mode-specific phases add the correct market fields without mixing Spot and Futures prices or risk figures.

## Run contract

Each analysis run will have:

- `run_id`, mode, requested time zone, and current status.
- A pre-flight capability result before Phase 01.
- Exactly 20 ordered phase records.
- For every phase: number, name, objective, start time, source, retrieval time, freshness, market time zone, completed tasks, results, missing data, limitations, risk findings, completion time, status, and next phase.
- Status values: `COMPLETED`, `INCOMPLETE`, `FAILED`, or `BLOCKED`.
- A final audit status and a final decision of `BUY`, `WAIT`, or `NO TRADE`.
- Source URLs and source labels for every material external claim.

The backend will preserve observed values separately from calculated metrics, assumptions, and qualitative interpretations. Statistical probability will be `NOT_ESTABLISHED` unless a documented validated method and adequate evidence support it.

## Dashboard structure

The dashboard will be rebuilt around the run contract rather than isolated endpoint cards:

1. **Pre-flight bar:** Binance Spot, USDⓈ-M, COIN-M, news, code execution, on-chain access, and clock status with consequences.
2. **Mode selector:** Spot Research and Futures Research, with the rules shown before starting a run.
3. **Run controls:** start, refresh, cancel/expire display, and read-only export.
4. **Phase timeline:** all 20 phases, current phase, status, timestamps, missing data, and limitations.
5. **Market coverage panel:** available, eligible, scanned, failed, excluded, newly listed, unique assets, and rate-limit information.
6. **Candidate funnel:** Stage 1 scan, Stage 2 news shortlist, Stage 3 deep-analysis shortlist, rejected candidates with reasons, and final maximum-10 ranking.
7. **Evidence panels:** news verification, technicals, liquidity/derivatives, on-chain/whale, fundamentals, historical validation, and model uncertainty.
8. **Trade timing cards:** entry zone, confirmation conditions, stop, targets, fees/slippage or funding, holding period, expiration, invalidation, and BST timestamps.
9. **Red-team and final audit:** counterarguments, critical risks, audit status, and signal validity.
10. **Final report:** executive summary, ranking, individual reports, risk report, final decision, and source directory.

The dashboard will display a clear `BLOCKED` or `INCOMPLETE` state when Render cannot reach Binance. CoinGecko global data remains a separately labeled fallback and will never be presented as Binance data.

## Implementation order

### Milestone 0 — Honest foundation

- Keep the existing owner login and read-only API boundary.
- Add the canonical run/phase response schema.
- Keep the existing pre-flight and phase-readiness checks as the capability gate.
- Add fixture-based tests for unavailable Binance, missing news, missing on-chain data, and missing current-time verification.

### Milestone 1 — Phase 01 market coverage

- Normalize Spot, USDⓈ-M, and COIN-M scanner outputs into one coverage schema.
- Preserve all available/eligible/scanned/failed/excluded counts.
- Add explicit missing-metric records for depth, volume surge, market cap, open interest, risk tags, and contract filters when unavailable.
- Add the staged-funnel fields without claiming that later phases ran.
- Expose the result as the first phase record in the dashboard.

The current scanners already perform useful metadata/ticker passes. They correctly mark the full institutional Stage 1 as incomplete because several metrics are not collected for every symbol. This behavior will be retained and made visible in the UI.

### Milestone 2 — News, verification, and catalyst evidence

- Run candidate-specific news collection after Phase 01.
- Preserve direct URLs, publisher, publication time, event time, sentiment, category, verification status, and rejection reasons.
- Keep RSS access separate from live web-search capability and disclose the difference.

### Milestone 3 — Technical, liquidity, derivatives, and on-chain evidence

- Map the existing technical, order-book, derivatives, historical, and on-chain services into phase records.
- Add explicit freshness and source timestamps.
- Keep Spot and Futures calculations separated.

### Milestone 4 — Risk, timing, ranking, red-team, and final audit

- Implement qualification gates and transparent risk-score components.
- Implement conditional entry windows in Bangladesh Standard Time (UTC+6), with expiration and invalidation rules.
- Never produce a fresh `BUY` after an expired or invalidated signal.
- Require Phase 18 red-team and Phase 19 final audit before Phase 20 output.

### Milestone 5 — Production dashboard and exports

- Replace the current mixed dashboard flow with the phase-based run view.
- Add JSON/CSV exports of the complete run with source and limitation fields.
- Verify login, health, preflight, blocked Binance behavior, fallback labeling, and rate-limit handling on Render.

## Current verified limitations

- Render shared IPs currently receive Binance public API blocking responses. A live Binance-backed signal must therefore be blocked until connectivity is available.
- CoinGecko is keyless and rate-limited. It is suitable only for low-frequency global context, not Binance market coverage.
- Backend RSS feeds are not equivalent to complete per-candidate web research and independent source verification.
- On-chain access is configuration-dependent and cannot be marked complete from configuration alone.
- Historical statistics and probabilities must remain `INCOMPLETE` or `NOT_ESTABLISHED` until the required data and validation exist.

## Acceptance criteria for the first redesigned release

- A user can choose Spot or Futures mode and see the mode rules.
- The pre-flight result is visible before a run starts.
- Phase 01 reports exact coverage counts and missing metrics.
- Binance blocking produces an honest `BLOCKED`/`INCOMPLETE` run, never fake prices.
- No candidate is shown as `BUY` without the required evidence and final audit.
- Every timestamp shown to the user includes BST, with UTC available for traceability.
- Existing owner login, exports, and Render smoke checks continue to pass.
