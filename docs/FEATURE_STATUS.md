# Feature status (honest)
## Tested here (Linux sandbox, 181 automated tests, ruff clean)
URL/filename/playlist/format/storage logic, SQLite and queue incl. recovery and retry, real ffmpeg conversion and tagging, yt-dlp against a local HTTP server including pause then resume via Range, Qt backend, all 14 pages render with no QML warnings, `--smoke-test` starts and exits 0 offscreen.

## NOT verified yet
- Windows .exe, installer, portable ZIP: built only by GitHub Actions; not run by us.
- Clean-VM install/uninstall/upgrade test.
- Real YouTube downloads (not tested; YouTube changes often, keep yt-dlp updated; Deno is bundled for its JS challenges).
- FFmpeg 5+ requirement: sandbox ffmpeg is 4.4 so Diagnostics flags it; the Windows build bundles 8.1.

## Incomplete
- Per-video overrides in the playlist UI are minimal.
- Post-action (exit/sleep/shutdown) countdown UI is not fully wired.
- Update flow downloads and verifies only; it does not self-install.
- Installer is unsigned.

## Limitations
No DRM or private/login content. Windows 10/11 x64 only.
