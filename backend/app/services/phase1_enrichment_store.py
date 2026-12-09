from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class PhaseOneEnrichmentStore:
    """Durable, run-scoped evidence ledger for bounded Phase 1 enrichment."""

    def __init__(self, database_path: str) -> None:
        self.database_path = database_path
        parent = os.path.dirname(database_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS phase1_enrichment_runs (
                    run_id TEXT PRIMARY KEY,
                    market TEXT NOT NULL,
                    quote_asset TEXT NOT NULL,
                    interval TEXT NOT NULL,
                    kline_limit INTEGER NOT NULL,
                    universe_hash TEXT NOT NULL,
                    universe_json TEXT NOT NULL,
                    total_symbols INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS phase1_enrichment_evidence (
                    run_id TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    status TEXT NOT NULL,
                    required_evidence_complete INTEGER NOT NULL DEFAULT 0,
                    attempts INTEGER NOT NULL DEFAULT 1,
                    payload_json TEXT NOT NULL,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    PRIMARY KEY (run_id, symbol),
                    FOREIGN KEY (run_id) REFERENCES phase1_enrichment_runs(run_id)
                );
                CREATE INDEX IF NOT EXISTS idx_phase1_evidence_run_status
                    ON phase1_enrichment_evidence(run_id, status);
                """
            )

    @staticmethod
    def _universe_hash(symbols: list[str]) -> str:
        canonical = json.dumps(sorted(set(symbols)), separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def create_run(
        self, *, market: str, quote_asset: str, interval: str,
        kline_limit: int, symbols: list[str], run_id: str | None = None,
    ) -> dict[str, Any]:
        normalized = list(dict.fromkeys(symbol.upper() for symbol in symbols if symbol.strip()))
        if not normalized:
            raise ValueError("enrichment universe must not be empty")
        run_id = run_id or f"p1-{uuid4().hex}"
        now = _now()
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO phase1_enrichment_runs
                   (run_id, market, quote_asset, interval, kline_limit, universe_hash,
                    universe_json, total_symbols, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(run_id) DO UPDATE SET updated_at=excluded.updated_at""",
                (run_id, market.upper(), quote_asset.upper(), interval, kline_limit,
                 self._universe_hash(normalized), json.dumps(normalized), len(normalized), now, now),
            )
        return self.get_run(run_id) or {}

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                "SELECT * FROM phase1_enrichment_runs WHERE run_id=?", (run_id,)
            ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["universe"] = json.loads(result.pop("universe_json"))
        return result

    def find_latest_run(
        self, *, market: str, quote_asset: str, interval: str,
        kline_limit: int, symbols: list[str],
    ) -> dict[str, Any] | None:
        requested_set = set(symbol.upper() for symbol in symbols if symbol.strip())
        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """SELECT run_id FROM phase1_enrichment_runs
                   WHERE market=? AND quote_asset=? AND interval=? AND kline_limit=?
                   ORDER BY updated_at DESC""",
                (market.upper(), quote_asset.upper(), interval, kline_limit),
            ).fetchall()
        for row in rows:
            candidate = self.get_run(row[0])
            if not candidate:
                continue
            candidate_set = set(candidate["universe"])
            overlap = len(candidate_set & requested_set) / max(len(candidate_set), len(requested_set), 1)
            if candidate_set == requested_set or overlap >= 0.95:
                return candidate
        return None

    @staticmethod
    def _required_complete(payload: dict[str, Any]) -> bool:
        order_book = payload.get("order_book") or {}
        volume = payload.get("volume_evidence") or {}
        market_cap = payload.get("market_cap_evidence") or {}
        return (
            payload.get("status") == "COMPLETED"
            and order_book.get("status") == "COMPLETED"
            and int(volume.get("candle_count") or 0) > 0
            and market_cap.get("status") == "AVAILABLE"
        )

    def save_results(self, run_id: str, results: list[dict[str, Any]]) -> None:
        now = _now()
        with self._connect() as connection:
            for payload in results:
                symbol = str(payload.get("symbol") or "").upper()
                if not symbol:
                    continue
                required_complete = int(self._required_complete(payload))
                connection.execute(
                    """INSERT INTO phase1_enrichment_evidence
                       (run_id, symbol, status, required_evidence_complete, attempts,
                        payload_json, first_seen_at, last_seen_at)
                       VALUES (?, ?, ?, ?, 1, ?, ?, ?)
                       ON CONFLICT(run_id, symbol) DO UPDATE SET
                         status=excluded.status,
                         required_evidence_complete=excluded.required_evidence_complete,
                         attempts=phase1_enrichment_evidence.attempts + 1,
                         payload_json=excluded.payload_json,
                         last_seen_at=excluded.last_seen_at""",
                    (run_id, symbol, payload.get("status", "FAILED"), required_complete,
                     json.dumps(payload, separators=(",", ":"), default=str), now, now),
                )
            connection.execute(
                "UPDATE phase1_enrichment_runs SET updated_at=? WHERE run_id=?", (now, run_id)
            )

    def summary(self, run_id: str) -> dict[str, Any]:
        run = self.get_run(run_id)
        if run is None:
            raise KeyError(run_id)
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT status, required_evidence_complete, COUNT(*)
                   FROM phase1_enrichment_evidence WHERE run_id=?
                   GROUP BY status, required_evidence_complete""", (run_id,)
            ).fetchall()
            symbols = connection.execute(
                """SELECT symbol, status, required_evidence_complete, payload_json
                   FROM phase1_enrichment_evidence WHERE run_id=? ORDER BY symbol""", (run_id,)
            ).fetchall()
        counts = {"COMPLETED": 0, "INCOMPLETE": 0, "FAILED": 0}
        required_complete_count = 0
        gap_counts = {
            "order_book_incomplete": 0,
            "volume_incomplete": 0,
            "market_cap_unavailable": 0,
            "provider_failed": 0,
        }
        for status, required, count in rows:
            counts[status] = counts.get(status, 0) + int(count)
            if required:
                required_complete_count += int(count)
        for row in symbols:
            try:
                payload = json.loads(row[3])
            except (TypeError, ValueError):
                payload = {}
            if row[1] == "FAILED":
                gap_counts["provider_failed"] += 1
            if (payload.get("order_book") or {}).get("status") != "COMPLETED":
                gap_counts["order_book_incomplete"] += 1
            if int((payload.get("volume_evidence") or {}).get("candle_count") or 0) <= 0:
                gap_counts["volume_incomplete"] += 1
            if (payload.get("market_cap_evidence") or {}).get("status") != "AVAILABLE":
                gap_counts["market_cap_unavailable"] += 1
        processed = len(symbols)
        total = int(run["total_symbols"])
        return {
            "run_id": run_id,
            "market": run["market"],
            "quote_asset": run["quote_asset"],
            "interval": run["interval"],
            "kline_limit": run["kline_limit"],
            "universe_hash": run["universe_hash"],
            "total_symbols": total,
            "processed_symbols": processed,
            "remaining_symbols": max(total - processed, 0),
            "status_counts": counts,
            "evidence_gap_counts": gap_counts,
            "required_evidence_complete_symbols": required_complete_count,
            "missing_required_evidence_symbols": max(total - required_complete_count, 0),
            "coverage_ratio": round(processed / total, 8) if total else 0.0,
            "required_coverage_ratio": round(required_complete_count / total, 8) if total else 0.0,
            "phase_status": "COMPLETED" if total > 0 and required_complete_count == total else "INCOMPLETE",
            "candidate_selection_allowed": False,
            "final_ranking_allowed": False,
            "symbols": [
                {"symbol": row[0], "status": row[1], "required_evidence_complete": bool(row[2])}
                for row in symbols
            ],
            "warning": "A complete run requires required evidence for every symbol; partial chunks never unlock ranking.",
        }
