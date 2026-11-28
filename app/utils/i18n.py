from __future__ import annotations

import json
from pathlib import Path

from .paths import app_root

LANGS = {"en": "English", "hi": "हिन्दी"}


class Translator:
    def __init__(self, lang: str = "en", directory: Path | None = None):
        self.dir = directory or (app_root() / "assets" / "translations")
        self.lang = "en"
        self._en = self._load("en")
        self._cur = self._en
        self.set_language(lang)

    def _load(self, lang: str) -> dict:
        try:
            return json.loads((self.dir / f"{lang}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def set_language(self, lang: str):
        if lang not in LANGS:
            lang = "en"
        self.lang = lang
        self._cur = self._en if lang == "en" else self._load(lang)

    def t(self, key: str) -> str:
        return self._cur.get(key) or self._en.get(key) or key

    def missing_keys(self, lang: str) -> list[str]:
        other = self._load(lang)
        return sorted(set(self._en) - set(other))
