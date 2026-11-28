"""Application entry point."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QAction, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import __version__
from .controllers.backend import Backend
from .utils import logging_setup, paths


def run(argv: list[str] | None = None) -> int:
    argv = list(argv if argv is not None else sys.argv)
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    log = logging_setup.setup()
    log.info("starting v%s", __version__)
    app = QApplication(argv)
    app.setApplicationName("YouTube Video Downloader Pro")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("AKASH991833")
    icon_path = paths.app_root() / "assets" / "logos" / "icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    backend = Backend()
    engine = QQmlApplicationEngine()
    ui_dir = paths.app_root() / "app" / "ui"
    engine.addImportPath(str(ui_dir))
    engine.rootContext().setContextProperty("appBackend", backend)
    engine.load(QUrl.fromLocalFile(str(ui_dir / "Main.qml")))
    if not engine.rootObjects():
        log.error("UI failed to load")
        return 1
    win = engine.rootObjects()[0]
    if "--smoke-test" in argv:
        # CI check: UI loaded, backend alive. Exit shortly after.
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1500, app.quit)
        code = app.exec()
        backend.shutdown()
        return code

    tray = None
    if backend.settings.get_bool("tray_enabled") and QSystemTrayIcon.isSystemTrayAvailable():
        tray = QSystemTrayIcon(app.windowIcon(), app)
        menu = QMenu()
        show = QAction("Show", menu)
        show.triggered.connect(lambda: (win.show(), win.raise_()))
        pause = QAction("Pause all", menu)
        pause.triggered.connect(backend.queue.pause_all)
        resume = QAction("Resume all", menu)
        resume.triggered.connect(backend.queue.resume_all)
        quit_ = QAction("Quit", menu)
        quit_.triggered.connect(app.quit)
        for a in (show, pause, resume, quit_):
            menu.addAction(a)
        tray.setContextMenu(menu)
        tray.show()
        app.setQuitOnLastWindowClosed(False)
        backend.allDone.connect(lambda: backend.settings.get_bool("notifications") and tray.showMessage("Downloads finished", "All queued downloads are done."))
        win.closing.connect(lambda _e: tray.showMessage("Still running", "Downloads continue in the tray.") if backend.queue.active_count() else None)
    code = app.exec()
    backend.shutdown()
    return code


if __name__ == "__main__":
    sys.exit(run())
