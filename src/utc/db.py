import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional
from contextlib import contextmanager

DEFAULT_DB_PATH = Path.home() / ".utc" / "data.db"


class Database:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DEFAULT_DB_PATH
        self._ensure_db_exists()

    def _ensure_db_exists(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        from .migrations import MigrationRunner
        runner = MigrationRunner(self.db_path)
        runner.migrate_up()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def get_running_entry(self) -> Optional[sqlite3.Row]:
        with self.connect() as conn:
            cursor = conn.execute(
                "SELECT * FROM entries WHERE end_time IS NULL ORDER BY start_time DESC LIMIT 1"
            )
            return cursor.fetchone()

    def check_overlap(
        self, start_time: str, end_time: str, exclude_id: Optional[int] = None
    ) -> Optional[sqlite3.Row]:
        query = """
        SELECT * FROM entries
        WHERE id != COALESCE(?, -1)
          AND end_time IS NOT NULL
          AND (
            (start_time <= ? AND end_time >= ?)
            OR (start_time <= ? AND end_time >= ?)
            OR (start_time >= ? AND end_time <= ?)
          )
        LIMIT 1
        """
        with self.connect() as conn:
            cursor = conn.execute(
                query, (exclude_id, start_time, start_time, end_time, end_time, start_time, end_time)
            )
            return cursor.fetchone()

    def insert_entry(
        self,
        start_time: str,
        description: Optional[str] = None,
        rate: Optional[float] = None,
        currency: Optional[str] = None,
    ) -> int:
        now = datetime.utcnow().isoformat() + "Z"
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO entries (start_time, description, rate, currency, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (start_time, description, rate, currency, now, now),
            )
            conn.commit()
            return cursor.lastrowid

    def update_entry(
        self,
        entry_id: int,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        description: Optional[str] = None,
        rate: Optional[float] = None,
        currency: Optional[str] = None,
    ) -> bool:
        updates = []
        params = []

        if start_time is not None:
            updates.append("start_time = ?")
            params.append(start_time)
        if end_time is not None:
            updates.append("end_time = ?")
            params.append(end_time)
        if description is not None:
            updates.append("description = ?")
            params.append(description)
        if rate is not None:
            updates.append("rate = ?")
            params.append(rate)
        if currency is not None:
            updates.append("currency = ?")
            params.append(currency)

        if not updates:
            return False

        now = datetime.utcnow().isoformat() + "Z"
        updates.append("updated_at = ?")
        params.append(now)
        params.append(entry_id)

        query = f"UPDATE entries SET {', '.join(updates)} WHERE id = ?"

        with self.connect() as conn:
            cursor = conn.execute(query, params)
            conn.commit()
            return cursor.rowcount > 0

    def delete_entry(self, entry_id: int) -> bool:
        with self.connect() as conn:
            cursor = conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
            conn.commit()
            return cursor.rowcount > 0

    def get_entry(self, entry_id: int) -> Optional[sqlite3.Row]:
        with self.connect() as conn:
            cursor = conn.execute("SELECT * FROM entries WHERE id = ?", (entry_id,))
            return cursor.fetchone()

    def list_entries(
        self,
        limit: Optional[int] = None,
        since: Optional[str] = None,
        to: Optional[str] = None,
    ) -> list[sqlite3.Row]:
        query = "SELECT * FROM entries WHERE 1=1"
        params = []

        if since:
            query += " AND start_time >= ?"
            params.append(since)
        if to:
            query += " AND start_time <= ?"
            params.append(to)

        query += " ORDER BY start_time DESC"

        if limit:
            query += " LIMIT ?"
            params.append(limit)

        with self.connect() as conn:
            cursor = conn.execute(query, params)
            return cursor.fetchall()

    def get_config(self, key: str) -> Optional[str]:
        with self.connect() as conn:
            cursor = conn.execute("SELECT value FROM config WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row["value"] if row else None

    def set_config(self, key: str, value: str):
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO config (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )
            conn.commit()

    def list_config(self) -> list[sqlite3.Row]:
        with self.connect() as conn:
            cursor = conn.execute("SELECT key, value FROM config ORDER BY key")
            return cursor.fetchall()

    def get_currency_rate(
        self, base: str, target: str, date: str
    ) -> Optional[float]:
        with self.connect() as conn:
            cursor = conn.execute(
                """
                SELECT rate FROM currency_rates
                WHERE base_currency = ? AND target_currency = ? AND cached_at = ?
                """,
                (base, target, date),
            )
            row = cursor.fetchone()
            return row["rate"] if row else None

    def set_currency_rate(self, base: str, target: str, rate: float, date: str):
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO currency_rates (base_currency, target_currency, rate, cached_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(base_currency, target_currency, cached_at)
                DO UPDATE SET rate = excluded.rate
                """,
                (base, target, rate, date),
            )
            conn.commit()
