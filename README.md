# YouTube Video Downloader Pro

A free, open-source Windows desktop app (Python, PySide6/QML, yt-dlp, FFmpeg) for downloading videos and audio you have the right to save, with a queue, playlist manager, converter and a modern dark UI.

> Use it only for content you own, that is licensed for download, or where the law and the site's terms allow it. The app does not bypass DRM, paywalls, logins or private content.

![Home](docs/screenshots/home.png)

## Features
- Video and audio download with quality picker (best, 4K to 144p, audio-only), MP4/MKV/WebM, MP3/M4A/Opus/FLAC/WAV
- Playlist manager: select, reorder, range select, numbering, skip existing
- Queue with concurrency limit, pause, resume, cancel, retry with backoff, crash recovery
- Subtitles, thumbnail and metadata embedding (ID3 tags and cover art)
- Built-in converter with ffprobe validation and batch mode
- Library and history (SQLite), duplicate song blocking (same video, or same title and length; also within a playlist batch and already-queued items; deleted files may be re-downloaded; setting "Block duplicate songs/videos" can be turned off), search
- Clipboard URL detection, scheduler, tray, notifications
- Diagnostics page, dependency checks, update check with checksum verification
- English and Hindi UI
- Portable mode (`portable.flag`) and per-user installer

## Screenshots
Rendered from the real QML UI (offscreen, Linux) at build time.

| | | |
|---|---|---|
| ![](docs/screenshots/new-download.png) | ![](docs/screenshots/playlist.png) | ![](docs/screenshots/active.png) |
| ![](docs/screenshots/library.png) | ![](docs/screenshots/converter.png) | ![](docs/screenshots/settings.png) |

## Install
Direct download: [Setup.exe](https://github.com/AKASH991833/YouTube-Video-Downloader/releases/latest/download/YouTube-Video-Downloader-Pro-Setup.exe) · [Portable ZIP](https://github.com/AKASH991833/YouTube-Video-Downloader/releases/latest/download/YouTube-Video-Downloader-Pro-Portable.zip) · [SHA256SUMS.txt](https://github.com/AKASH991833/YouTube-Video-Downloader/releases/latest/download/SHA256SUMS.txt)

Or see Releases: `YouTube-Video-Downloader-Pro-Setup.exe` (per-user, no admin) or `YouTube-Video-Downloader-Pro-Portable.zip`. Check the file against `SHA256SUMS.txt`. The installer is **not code-signed**, so Windows SmartScreen may warn.

## Develop
```
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements-dev.txt
python scripts/fetch_dependencies.py   # FFmpeg + Deno, SHA-256 verified
python main.py
python -m pytest tests -q
python -m ruff check app tests
```
Build: `scripts\build.ps1` then `scripts\package.ps1` (needs Inno Setup). CI does this in `.github/workflows/windows-build.yml`.

## Docs
[Architecture](docs/ARCHITECTURE.md) · [Feature status](docs/FEATURE_STATUS.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [Third party](THIRD_PARTY_NOTICES.md)

MIT licensed.
