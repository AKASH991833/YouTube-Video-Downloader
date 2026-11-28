# Architecture
- `app/core`: pure logic (URLs, filenames, formats, extractor, downloader, converter, metadata). No Qt.
- `app/database`: SQLite with versioned migrations; repositories for settings, tasks, history, presets, playlists.
- `app/services`: queue, crash recovery, dependencies, updates, scheduler, clipboard, notifications.
- `app/controllers/backend.py`: QObject exposed to QML as `appBackend`; list models in `app/models`.
- `app/ui`: QML (Theme singleton, components, 14 pages).
- Downloads run in worker threads; UI updates through Qt signals. Partial files use `.part` and resume with HTTP Range.
- Data: `%LOCALAPPDATA%\YouTubeVideoDownloaderPro`, or next to the exe when `portable.flag` exists.
- Decisions: PySide6 chosen for native QML and LGPL; yt-dlp used as a library; ffprobe validates every finished file.
