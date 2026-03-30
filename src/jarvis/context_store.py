"""
NEXUS AI Local Context Store
============================

SQLite-backed local memory for command context and future sync/export.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Optional


class LocalContextStore:
    """Persist conversation turns and lightweight preferences locally."""

    def __init__(self, base_dir: Optional[Path] = None):
        root = base_dir or Path(__file__).resolve().parents[2]
        self.data_dir = root / "data"
        self.sql_dir = root / "sql"
        self.db_path = self.data_dir / "nexus_context.db"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.sql_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_schema(self) -> None:
        schema_file = self.sql_dir / "001_context_schema.sql"
        if schema_file.exists():
            schema = schema_file.read_text(encoding="utf-8")
        else:
            schema = """
            CREATE TABLE IF NOT EXISTS conversation_turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at REAL NOT NULL,
                mode TEXT NOT NULL,
                user_text TEXT NOT NULL,
                assistant_text TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS assistant_preferences (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_turns_created_at
            ON conversation_turns(created_at DESC);
            """

        with self._connect() as conn:
            conn.executescript(schema)

    def save_turn(self, user_text: str, assistant_text: str, mode: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO conversation_turns(created_at, mode, user_text, assistant_text)
                VALUES (?, ?, ?, ?)
                """,
                (time.time(), mode, user_text, assistant_text),
            )

    def load_recent_turns(self, limit: int = 24) -> List[Dict[str, str]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT created_at, mode, user_text, assistant_text
                FROM conversation_turns
                ORDER BY id DESC
                LIMIT ?
                """,
                (max(1, int(limit)),),
            ).fetchall()

        ordered = reversed(rows)
        return [
            {
                "timestamp": float(row["created_at"]),
                "mode": str(row["mode"]),
                "user": str(row["user_text"]),
                "assistant": str(row["assistant_text"]),
            }
            for row in ordered
        ]

    def set_preference(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO assistant_preferences(key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, value, time.time()),
            )

    def get_preference(self, key: str) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM assistant_preferences WHERE key = ?",
                (key,),
            ).fetchone()
        if not row:
            return None
        return str(row["value"])

    def export_json(self, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "exported_at": time.time(),
            "conversation_turns": self.load_recent_turns(limit=10000),
            "preferences": self._all_preferences(),
        }
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return output_path

    def import_json(self, input_path: Path, merge: bool = True) -> int:
        if not input_path.exists():
            raise FileNotFoundError(f"Import file not found: {input_path}")

        raw = json.loads(input_path.read_text(encoding="utf-8"))
        turns = raw.get("conversation_turns", [])
        prefs = raw.get("preferences", {})

        imported_count = 0
        with self._connect() as conn:
            if not merge:
                conn.execute("DELETE FROM conversation_turns")
                conn.execute("DELETE FROM assistant_preferences")

            for turn in turns:
                conn.execute(
                    """
                    INSERT INTO conversation_turns(created_at, mode, user_text, assistant_text)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        float(turn.get("timestamp", time.time())),
                        str(turn.get("mode", "chat")),
                        str(turn.get("user", "")),
                        str(turn.get("assistant", "")),
                    ),
                )
                imported_count += 1

            for key, value in prefs.items():
                conn.execute(
                    """
                    INSERT INTO assistant_preferences(key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        updated_at = excluded.updated_at
                    """,
                    (str(key), str(value), time.time()),
                )

        return imported_count

    def _all_preferences(self) -> Dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM assistant_preferences").fetchall()
        return {str(row["key"]): str(row["value"]) for row in rows}
