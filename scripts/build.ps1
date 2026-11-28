# Build the Windows app folder with PyInstaller. Requires dependencies/ (run fetch_dependencies.py first).
$ErrorActionPreference = "Stop"
.\.venv\Scripts\python scripts\verify_dependencies.py
.\.venv\Scripts\pyinstaller --noconfirm --clean ytdp.spec
Write-Host "Built dist\YouTube-Video-Downloader-Pro\"
