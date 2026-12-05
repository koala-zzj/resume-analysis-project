"""SQLite-backed run history.

A run record is metadata plus one JSON payload, so the schema stays stable
while agents evolve. WAL mode keeps reads fast while a long graph run writes.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id     TEXT PRIMARY KEY,
    status     TEXT NOT NULL,
    job_title  TEXT,
    score      INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    payload    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at DESC);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SQLiteRunStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._session() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(_SCHEMA)

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save(self, record: dict) -> None:
        run_id = str(record["run_id"])
        status = str(record.get("status") or "unknown")
        payload = record.get("payload") or {}
        job_title = str(record.get("job_title") or payload.get("report", {}).get("job_title") or "")
        report = payload.get("report") or {}
        match = report.get("match") or {}
        score = record.get("score")
        if score is None:
            score = match.get("match_score")
        now = _utc_now()
        created_at = str(record.get("created_at") or now)

        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO runs (run_id, status, job_title, score, created_at, updated_at, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    status = excluded.status,
                    job_title = excluded.job_title,
                    score = excluded.score,
                    updated_at = excluded.updated_at,
                    payload = excluded.payload
                """,
                (
                    run_id,
                    status,
                    job_title,
                    int(score) if isinstance(score, (int, float)) else None,
                    created_at,
                    now,
                    json.dumps(payload, ensure_ascii=False, default=str),
                ),
            )

    def _row_to_record(self, row: sqlite3.Row) -> dict:
        return {
            "run_id": row["run_id"],
            "status": row["status"],
            "job_title": row["job_title"],
            "score": row["score"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "payload": json.loads(row["payload"]),
        }

    def get(self, run_id: str) -> dict | None:
        with self._session() as conn:
            row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        return self._row_to_record(row) if row else None

    def list_runs(self, limit: int = 20) -> list[dict]:
        limit = max(1, min(int(limit), 100))
        with self._session() as conn:
            rows = conn.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def close(self) -> None:
        # Connections are per-operation; nothing to release.
        return None