from __future__ import annotations

from ..core.url_tools import KIND_OTHER, classify


class ClipboardWatcher:
    """Pure logic: decide whether new clipboard text is worth offering. The Qt side polls and calls offer()."""

    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self._last = ""

    def offer(self, text: str) -> str | None:
        if not self.enabled or not text or text == self._last:
            return None
        self._last = text
        info = classify(text.strip())
        if info.valid and info.kind != KIND_OTHER:
            return info.url
        return None
