"""SQLite connection with versioned migrations (files named NNNN_name.sql)."""
from __future__ import annotations

import re
import sqlite3
import threading
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


class Database:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.migrate()

    def migrate(self) -> int:
        with self._lock:
            self.conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, name TEXT, applied_at TEXT DEFAULT (datetime('now')))")
            done = {r[0] for r in self.conn.execute("SELECT version FROM schema_version")}
            applied = 0
            for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
                m = re.match(r"^(\d+)_", f.name)
                if not m:
                    continue
                ver = int(m.group(1))
                if ver in done:
                    continue
                self.conn.execute("BEGIN")
                try:
                    for stmt in _split(f.read_text(encoding="utf-8")):
                        self.conn.execute(stmt)
                    self.conn.execute("INSERT INTO schema_version(version,name) VALUES (?,?)", (ver, f.name))
                    self.conn.execute("COMMIT")
                    applied += 1
                except Exception:
                    self.conn.execute("ROLLBACK")
                    raise
            return applied

    def version(self) -> int:
        with self._lock:
            return self.conn.execute("SELECT COALESCE(MAX(version),0) FROM schema_version").fetchone()[0]

    def execute(self, sql: str, params: tuple | list = ()):
        with self._lock:
            return self.conn.execute(sql, params)

    def query(self, sql: str, params: tuple | list = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self.conn.execute(sql, params).fetchall()

    def one(self, sql: str, params: tuple | list = ()):
        with self._lock:
            return self.conn.execute(sql, params).fetchone()

    def close(self):
        with self._lock:
            self.conn.close()


def _split(script: str) -> list[str]:
    out, buf = [], []
    for line in script.splitlines():
        buf.append(line)
        if line.rstrip().endswith(";"):
            stmt = "\n".join(buf).strip()
            if stmt:
                out.append(stmt)
            buf = []
    tail = "\n".join(buf).strip()
    if tail:
        out.append(tail)
    return out
