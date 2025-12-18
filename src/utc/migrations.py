import sqlite3
import re
from pathlib import Path
from typing import List, Tuple, Optional
from datetime import datetime, timezone

MIGRATIONS_DIR = Path(__file__).parent / "db" / "migrations"


class MigrationError(Exception):
    pass


class MigrationRunner:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    def _ensure_migrations_table(self, conn: sqlite3.Connection):
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL,
                description TEXT
            )
            """
        )

        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='entries'")
        has_entries = cursor.fetchone() is not None

        cursor.execute("SELECT COUNT(*) FROM schema_migrations")
        migration_count = cursor.fetchone()[0]

        if has_entries and migration_count == 0:
            now = datetime.now(timezone.utc).isoformat()
            cursor.execute(
                "INSERT INTO schema_migrations (version, applied_at, description) VALUES (?, ?, ?)",
                ("001", now, "Initial schema (existing database)")
            )
            conn.commit()

    def _parse_migration_file(self, path: Path) -> Tuple[str, str, str, str]:
        content = path.read_text()

        match = re.search(r"-- Migration:\s*(\d+)_(.+)", content)
        if not match:
            raise MigrationError(f"Invalid migration file format: {path.name}")

        version = match.group(1)
        description = match.group(2).replace("_", " ")

        up_match = re.search(r"-- UP\s*\n(.*?)-- DOWN", content, re.DOTALL)
        down_match = re.search(r"-- DOWN\s*\n(.*?)$", content, re.DOTALL)

        if not up_match or not down_match:
            raise MigrationError(f"Missing UP or DOWN section in {path.name}")

        up_sql = up_match.group(1).strip()
        down_sql = down_match.group(1).strip()

        return version, description, up_sql, down_sql

    def _get_applied_versions(self, conn: sqlite3.Connection) -> List[str]:
        cursor = conn.cursor()
        cursor.execute("SELECT version FROM schema_migrations ORDER BY version")
        return [row[0] for row in cursor.fetchall()]

    def _get_pending_migrations(self) -> List[Tuple[str, Path]]:
        if not MIGRATIONS_DIR.exists():
            return []

        migrations = []
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            match = re.match(r"^(\d+)_(.+)\.sql$", path.name)
            if match:
                version = match.group(1)
                migrations.append((version, path))

        with sqlite3.connect(self.db_path) as conn:
            self._ensure_migrations_table(conn)
            applied = self._get_applied_versions(conn)

        return [(v, p) for v, p in migrations if v not in applied]

    def migrate_up(self, target: Optional[str] = None) -> int:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        pending = self._get_pending_migrations()

        if target:
            pending = [(v, p) for v, p in pending if v <= target]

        applied_count = 0

        for version, path in pending:
            try:
                _, description, up_sql, _ = self._parse_migration_file(path)

                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("BEGIN")
                    try:
                        conn.executescript(up_sql)
                        now = datetime.now(timezone.utc).isoformat()
                        conn.execute(
                            "INSERT INTO schema_migrations (version, applied_at, description) VALUES (?, ?, ?)",
                            (version, now, description)
                        )
                        conn.commit()
                        applied_count += 1
                    except Exception as e:
                        conn.rollback()
                        raise MigrationError(f"Failed to apply migration {version}: {e}")
            except MigrationError:
                raise

        return applied_count

    def migrate_down(self, target: str) -> int:
        with sqlite3.connect(self.db_path) as conn:
            self._ensure_migrations_table(conn)
            applied = self._get_applied_versions(conn)

        to_rollback = [v for v in applied if v > target]
        to_rollback.sort(reverse=True)

        rollback_count = 0

        for version in to_rollback:
            migration_file = MIGRATIONS_DIR / f"{version}_*.sql"
            paths = list(MIGRATIONS_DIR.glob(f"{version}_*.sql"))

            if not paths:
                raise MigrationError(f"Migration file for version {version} not found")

            path = paths[0]

            try:
                _, _, _, down_sql = self._parse_migration_file(path)

                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("BEGIN")
                    try:
                        conn.executescript(down_sql)
                        conn.execute("DELETE FROM schema_migrations WHERE version = ?", (version,))
                        conn.commit()
                        rollback_count += 1
                    except Exception as e:
                        conn.rollback()
                        raise MigrationError(f"Failed to rollback migration {version}: {e}")
            except MigrationError:
                raise

        return rollback_count

    def status(self) -> List[dict]:
        if not MIGRATIONS_DIR.exists():
            return []

        all_migrations = []
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            match = re.match(r"^(\d+)_(.+)\.sql$", path.name)
            if match:
                version = match.group(1)
                description = match.group(2).replace("_", " ")
                all_migrations.append({"version": version, "description": description, "path": path})

        with sqlite3.connect(self.db_path) as conn:
            self._ensure_migrations_table(conn)
            cursor = conn.cursor()
            cursor.execute("SELECT version, applied_at FROM schema_migrations")
            applied_map = {row[0]: row[1] for row in cursor.fetchall()}

        status_list = []
        for mig in all_migrations:
            status_list.append({
                "version": mig["version"],
                "description": mig["description"],
                "applied": mig["version"] in applied_map,
                "applied_at": applied_map.get(mig["version"])
            })

        return status_list
