# PyInstaller spec. Build with: pyinstaller --noconfirm --clean ytdp.spec
from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules("yt_dlp") + ["mutagen"]
a = Analysis(
    ["main.py"],
    pathex=["."],
    datas=[("app/ui", "app/ui"), ("app/database/migrations", "app/database/migrations"), ("assets", "assets"),
           ("dependencies", "dependencies"), ("LICENSE", "."), ("THIRD_PARTY_NOTICES.md", ".")],
    hiddenimports=hidden,
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtCharts",
              "PySide6.QtDataVisualization", "PySide6.QtQuick3D", "PySide6.QtPdf", "PySide6.QtBluetooth", "PySide6.QtSensors"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="YouTube-Video-Downloader-Pro", console=False,
          icon="assets/logos/icon.ico", version=None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="YouTube-Video-Downloader-Pro")
