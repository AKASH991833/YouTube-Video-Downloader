from __future__ import annotations

import logging
import logging.handlers

from ..database.repositories import redact
from . import paths


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(str(record.getMessage()))
        record.args = ()
        return True


def setup(level: int = logging.INFO) -> logging.Logger:
    log = logging.getLogger("ytdp")
    if log.handlers:
        return log
    log.setLevel(level)
    h = logging.handlers.RotatingFileHandler(paths.log_dir() / "app.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    h.addFilter(RedactingFilter())
    log.addHandler(h)
    return log
