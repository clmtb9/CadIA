"""Local SQLite store for CadIA Link (device identity, pending results queue, local journal)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any


class LinkLocalStore:
    """Standard-library SQLite persistence for CadIA Link session process."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS device_identity (
                    device_id TEXT PRIMARY KEY,
                    link_token TEXT NOT NULL,
                    api_base_url TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS pending_results (
                    job_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS local_journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    level TEXT NOT NULL,
                    event TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_identity(self, device_id: str, link_token: str, api_base_url: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute("DELETE FROM device_identity")
            conn.execute(
                """
                INSERT INTO device_identity (device_id, link_token, api_base_url, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (device_id, link_token, api_base_url, now),
            )
            conn.commit()

    def load_identity(self) -> dict[str, str] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT device_id, link_token, api_base_url, updated_at FROM device_identity LIMIT 1"
            ).fetchone()
        if row is None:
            return None
        return {
            "device_id": str(row["device_id"]),
            "link_token": str(row["link_token"]),
            "api_base_url": str(row["api_base_url"]),
            "updated_at": str(row["updated_at"]),
        }

    def enqueue_pending_result(self, job_id: str, payload: dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        serialized = json.dumps(payload, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO pending_results (job_id, payload_json, attempts, created_at)
                VALUES (
                    ?,
                    ?,
                    COALESCE((SELECT attempts FROM pending_results WHERE job_id = ?), 0),
                    ?
                )
                """,
                (job_id, serialized, job_id, now),
            )
            conn.commit()

    def list_pending_results(self) -> list[tuple[str, dict[str, Any], int]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT job_id, payload_json, attempts FROM pending_results ORDER BY created_at ASC"
            ).fetchall()
        items: list[tuple[str, dict[str, Any], int]] = []
        for row in rows:
            items.append(
                (
                    str(row["job_id"]),
                    json.loads(str(row["payload_json"])),
                    int(row["attempts"]),
                )
            )
        return items

    def increment_attempt(self, job_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE pending_results SET attempts = attempts + 1 WHERE job_id = ?",
                (job_id,),
            )
            conn.commit()

    def remove_pending_result(self, job_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM pending_results WHERE job_id = ?", (job_id,))
            conn.commit()

    def log_event(self, level: str, event: str, detail: dict[str, Any] | None = None) -> None:
        safe: dict[str, Any] = {}
        if detail:
            for key, value in detail.items():
                if any(secret in key.lower() for secret in ("token", "password", "secret", "key")):
                    continue
                safe[key] = value
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO local_journal (level, event, detail_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (level[:16], event[:64], json.dumps(safe, ensure_ascii=False), now),
            )
            conn.execute(
                """
                DELETE FROM local_journal
                WHERE id NOT IN (SELECT id FROM local_journal ORDER BY id DESC LIMIT 500)
                """
            )
            conn.commit()

    def recent_journal(self, limit: int = 50) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 500))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT level, event, detail_json, created_at
                FROM local_journal
                ORDER BY id DESC
                LIMIT ?
                """,
                (bounded,),
            ).fetchall()
        return [
            {
                "level": str(row["level"]),
                "event": str(row["event"]),
                "detail": json.loads(str(row["detail_json"])),
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]
