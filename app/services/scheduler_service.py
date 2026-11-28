from __future__ import annotations

from datetime import datetime, timedelta


def parse_when(text: str, now: datetime | None = None) -> str:
    """'HH:MM' (today, or tomorrow if passed) or 'YYYY-MM-DD HH:MM' -> sqlite datetime string."""
    now = now or datetime.now()
    text = text.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    t = datetime.strptime(text, "%H:%M")
    cand = now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
    if cand <= now:
        cand = cand + timedelta(days=1)
    return cand.strftime("%Y-%m-%d %H:%M:%S")
