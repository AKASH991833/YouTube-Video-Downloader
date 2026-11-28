CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  url TEXT NOT NULL,
  video_id TEXT,
  title TEXT,
  channel TEXT,
  thumbnail TEXT,
  playlist_id TEXT,
  playlist_title TEXT,
  playlist_index INTEGER,
  spec_json TEXT NOT NULL DEFAULT '{}',
  dest_dir TEXT NOT NULL,
  filename TEXT,
  status TEXT NOT NULL DEFAULT 'queued',
  priority INTEGER NOT NULL DEFAULT 0,
  position INTEGER NOT NULL DEFAULT 0,
  progress REAL NOT NULL DEFAULT 0,
  total_bytes INTEGER,
  downloaded_bytes INTEGER NOT NULL DEFAULT 0,
  speed REAL,
  eta INTEGER,
  error TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  scheduled_at TEXT,
  output_path TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_tasks_status ON tasks(status);
CREATE UNIQUE INDEX idx_tasks_active_unique ON tasks(video_id, dest_dir, status)
  WHERE status IN ('queued','waiting','downloading','paused') AND video_id IS NOT NULL;
CREATE TABLE history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER,
  video_id TEXT,
  url TEXT,
  title TEXT,
  channel TEXT,
  kind TEXT,
  format TEXT,
  quality TEXT,
  size_bytes INTEGER,
  duration INTEGER,
  file_path TEXT,
  thumbnail TEXT,
  playlist_id TEXT,
  playlist_title TEXT,
  sha256 TEXT,
  completed_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_history_video ON history(video_id);
CREATE TABLE playlists (
  id TEXT PRIMARY KEY,
  title TEXT,
  url TEXT,
  total INTEGER,
  last_synced TEXT,
  known_ids TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE presets (name TEXT PRIMARY KEY, kind TEXT NOT NULL, spec_json TEXT NOT NULL);
CREATE TABLE conversions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  src TEXT, dst TEXT, operation TEXT, status TEXT, error TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE recent_urls (url TEXT PRIMARY KEY, used_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE error_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  scope TEXT, message TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
