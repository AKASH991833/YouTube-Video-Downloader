"""Small repository layer over SQLite. All SQL is parameterised."""
from __future__ import annotations

import csv
import io
import json
import os
import sqlite3

from .connection import Database

DEFAULT_SETTINGS = {
    "download_dir": "",
    "audio_dir": "",
    "video_dir": "",
    "default_preset": "full_hd",
    "default_container": "mp4",
    "default_audio_format": "mp3",
    "numbering": "none",
    "number_padding": "3",
    "name_template": "{title}",
    "theme": "system",
    "language": "en",
    "max_concurrent": "2",
    "fragments": "4",
    "speed_limit_kbps": "0",
    "retry_limit": "5",
    "clipboard_monitor": "false",
    "notifications": "true",
    "block_duplicates": "true",
    "auto_update_engine": "false",
    "quality_fallback": "next_lower",
    "post_action": "none",
    "tray_enabled": "true",
    "window_geometry": "",
    "separate_av_folders": "false",
    "playlist_folder": "true",
    "organize_by": "none",
}

ACTIVE = ("queued", "waiting", "downloading", "paused", "analyzing", "merging", "converting", "embedding")
TERMINAL = ("completed", "failed", "cancelled", "skipped")


class Settings:
    def __init__(self, db: Database):
        self.db = db

    def get(self, key: str, default: str | None = None) -> str:
        row = self.db.one("SELECT value FROM settings WHERE key=?", (key,))
        if row:
            return row[0]
        return DEFAULT_SETTINGS.get(key, default or "")

    def set(self, key: str, value) -> None:
        self.db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))

    def get_int(self, key: str) -> int:
        try:
            return int(self.get(key))
        except ValueError:
            return int(DEFAULT_SETTINGS.get(key, "0") or 0)

    def get_bool(self, key: str) -> bool:
        return self.get(key).lower() in ("1", "true", "yes", "on")

    def all(self) -> dict:
        d = dict(DEFAULT_SETTINGS)
        d.update({r[0]: r[1] for r in self.db.query("SELECT key,value FROM settings")})
        return d

    def reset(self) -> None:
        self.db.execute("DELETE FROM settings")

    def export_json(self) -> str:
        d = self.all()
        d.pop("window_geometry", None)
        return json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True)

    def import_json(self, text: str) -> int:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("settings file must be a JSON object")
        n = 0
        for k, v in data.items():
            if k in DEFAULT_SETTINGS and isinstance(v, (str, int, float, bool)):
                self.set(k, str(v).lower() if isinstance(v, bool) else v)
                n += 1
        return n


class Tasks:
    def __init__(self, db: Database):
        self.db = db

    def active_rows(self):
        q = ",".join("?" * len(ACTIVE))
        return self.db.query(f"SELECT video_id,title FROM tasks WHERE status IN ({q})", ACTIVE)

    def add(self, *, url: str, dest_dir: str, spec: dict, video_id: str | None = None, title: str = "",
            channel: str = "", thumbnail: str = "", playlist_id: str | None = None, playlist_title: str = "",
            playlist_index: int | None = None, filename: str | None = None, priority: int = 0,
            scheduled_at: str | None = None) -> int | None:
        """Returns the task id, or None if an identical active task already exists (duplicate protection)."""
        pos = self.db.one("SELECT COALESCE(MAX(position),0)+1 FROM tasks")[0]
        try:
            cur = self.db.execute(
                "INSERT INTO tasks(url,video_id,title,channel,thumbnail,playlist_id,playlist_title,playlist_index,"
                "spec_json,dest_dir,filename,priority,position,scheduled_at,status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (url, video_id, title, channel, thumbnail, playlist_id, playlist_title, playlist_index,
                 json.dumps(spec, sort_keys=True), dest_dir, filename, priority, pos, scheduled_at,
                 "waiting" if scheduled_at else "queued"))
        except sqlite3.IntegrityError:
            return None
        return cur.lastrowid

    def get(self, task_id: int):
        return self.db.one("SELECT * FROM tasks WHERE id=?", (task_id,))

    def list(self, statuses: tuple[str, ...] | None = None):
        if statuses:
            q = ",".join("?" * len(statuses))
            return self.db.query(f"SELECT * FROM tasks WHERE status IN ({q}) ORDER BY priority DESC, position", statuses)
        return self.db.query("SELECT * FROM tasks ORDER BY priority DESC, position")

    def next_runnable(self, now_iso: str):
        return self.db.one(
            "SELECT * FROM tasks WHERE status='queued' OR (status='waiting' AND scheduled_at IS NOT NULL AND scheduled_at<=?) "
            "ORDER BY priority DESC, position LIMIT 1", (now_iso,))

    def update(self, task_id: int, **fields) -> None:
        allowed = {"status", "progress", "total_bytes", "downloaded_bytes", "speed", "eta", "error", "attempts",
                   "output_path", "filename", "priority", "position", "dest_dir", "title", "scheduled_at", "spec_json"}
        bad = set(fields) - allowed
        if bad:
            raise ValueError(f"unknown task fields: {sorted(bad)}")
        if not fields:
            return
        cols = ",".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE tasks SET {cols}, updated_at=datetime('now') WHERE id=?", (*fields.values(), task_id))

    def remove(self, task_id: int) -> None:
        self.db.execute("DELETE FROM tasks WHERE id=?", (task_id,))

    def move(self, task_id: int, direction: int) -> None:
        """direction -1 = up, +1 = down within the same priority."""
        t = self.get(task_id)
        if not t:
            return
        op = "<" if direction < 0 else ">"
        order = "DESC" if direction < 0 else "ASC"
        other = self.db.one(
            f"SELECT id, position FROM tasks WHERE priority=? AND position{op}? AND status IN ('queued','waiting','paused') "
            f"ORDER BY position {order} LIMIT 1", (t["priority"], t["position"]))
        if other:
            self.update(task_id, position=other["position"])
            self.update(other["id"], position=t["position"])

    def counts(self) -> dict:
        d = {r[0]: r[1] for r in self.db.query("SELECT status, COUNT(*) FROM tasks GROUP BY status")}
        return d

    def clear_finished(self, statuses=("completed", "cancelled", "skipped")) -> int:
        q = ",".join("?" * len(statuses))
        return self.db.execute(f"DELETE FROM tasks WHERE status IN ({q})", statuses).rowcount


class History:
    def __init__(self, db: Database):
        self.db = db

    def add(self, **f) -> int:
        cols = ",".join(f)
        ph = ",".join("?" * len(f))
        return self.db.execute(f"INSERT INTO history({cols}) VALUES ({ph})", tuple(f.values())).lastrowid

    def downloaded_ids(self) -> set[str]:
        return {r[0] for r in self.db.query("SELECT DISTINCT video_id FROM history WHERE video_id IS NOT NULL AND video_id<>''")}

    def recent_for_duplicates(self, limit: int = 20000):
        return self.db.query("SELECT video_id,title,file_path,kind,duration FROM history ORDER BY id DESC LIMIT ?", (limit,))

    def find_by_video(self, video_id: str):
        return self.db.query("SELECT * FROM history WHERE video_id=? ORDER BY completed_at DESC", (video_id,))

    def find_by_hash(self, sha256: str):
        return self.db.query("SELECT * FROM history WHERE sha256=?", (sha256,))

    def search(self, text: str = "", kind: str = "", sort: str = "date", limit: int = 500):
        order = {"date": "completed_at DESC", "title": "title COLLATE NOCASE", "size": "size_bytes DESC"}.get(sort, "completed_at DESC")
        sql = "SELECT * FROM history WHERE 1=1"
        params: list = []
        if text:
            sql += " AND (title LIKE ? OR channel LIKE ?)"
            params += [f"%{text}%", f"%{text}%"]
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        sql += f" ORDER BY {order} LIMIT ?"
        params.append(limit)
        return self.db.query(sql, params)

    def missing_files(self) -> list[int]:
        return [r["id"] for r in self.db.query("SELECT id,file_path FROM history") if r["file_path"] and not os.path.exists(r["file_path"])]

    def delete(self, history_id: int, delete_file: bool = False) -> None:
        if delete_file:
            r = self.db.one("SELECT file_path FROM history WHERE id=?", (history_id,))
            if r and r[0] and os.path.isfile(r[0]):
                os.remove(r[0])
        self.db.execute("DELETE FROM history WHERE id=?", (history_id,))

    def clear(self) -> None:
        """Clears records only; never touches files."""
        self.db.execute("DELETE FROM history")

    def export_csv(self) -> str:
        rows = self.db.query("SELECT completed_at,title,channel,kind,format,quality,size_bytes,duration,file_path,url FROM history ORDER BY completed_at DESC")
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["completed_at", "title", "channel", "kind", "format", "quality", "size_bytes", "duration", "file_path", "url"])
        for r in rows:
            w.writerow([_csv_safe(c) for c in tuple(r)])
        return buf.getvalue()

    def stats(self) -> dict:
        r = self.db.one("SELECT COUNT(*) c, COALESCE(SUM(size_bytes),0) s, "
                        "SUM(kind='video') v, SUM(kind='audio') a FROM history")
        pls = self.db.one("SELECT COUNT(DISTINCT playlist_id) FROM history WHERE playlist_id IS NOT NULL AND playlist_id<>''")[0]
        return {"total": r["c"], "bytes": r["s"], "videos": r["v"] or 0, "audio": r["a"] or 0, "playlists": pls}

    def daily_activity(self, days: int = 14) -> list[tuple[str, int]]:
        rows = self.db.query("SELECT date(completed_at) d, COUNT(*) c FROM history WHERE completed_at>=date('now', ?) GROUP BY d ORDER BY d",
                             (f"-{int(days)} days",))
        return [(r["d"], r["c"]) for r in rows]


def _csv_safe(v):
    """Prevent spreadsheet formula injection from titles like '=cmd|...'."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


class Presets:
    def __init__(self, db: Database):
        self.db = db

    def save(self, name: str, kind: str, spec: dict) -> None:
        self.db.execute("INSERT INTO presets(name,kind,spec_json) VALUES(?,?,?) ON CONFLICT(name) DO UPDATE SET kind=excluded.kind, spec_json=excluded.spec_json",
                        (name, kind, json.dumps(spec, sort_keys=True)))

    def all(self) -> dict[str, dict]:
        return {r["name"]: json.loads(r["spec_json"]) for r in self.db.query("SELECT * FROM presets ORDER BY name")}

    def delete(self, name: str) -> None:
        self.db.execute("DELETE FROM presets WHERE name=?", (name,))


class Playlists:
    def __init__(self, db: Database):
        self.db = db

    def save(self, pid: str, title: str, url: str, ids: list[str]) -> None:
        self.db.execute(
            "INSERT INTO playlists(id,title,url,total,last_synced,known_ids) VALUES(?,?,?,?,datetime('now'),?) "
            "ON CONFLICT(id) DO UPDATE SET title=excluded.title,total=excluded.total,last_synced=excluded.last_synced,known_ids=excluded.known_ids",
            (pid, title, url, len(ids), json.dumps(ids)))

    def new_since_last_sync(self, pid: str, current_ids: list[str]) -> list[str]:
        r = self.db.one("SELECT known_ids FROM playlists WHERE id=?", (pid,))
        if not r:
            return []
        known = set(json.loads(r[0]))
        return [i for i in current_ids if i not in known]


def log_error(db: Database, scope: str, message: str) -> None:
    db.execute("INSERT INTO error_log(scope,message) VALUES (?,?)", (scope, redact(message)[:2000]))


def redact(text: str) -> str:
    """Strip likely secrets before anything is stored or exported."""
    import re
    text = re.sub(r"(?i)(cookie|authorization|token|password|apikey|api_key|sid|sapisid)(\s*[:=]\s*)[^\s;&]+", r"\1\2[redacted]", text)
    text = re.sub(r"([?&](?:key|token|signature|sig|sid)=)[^&\s]+", r"\1[redacted]", text, flags=re.I)
    return text
