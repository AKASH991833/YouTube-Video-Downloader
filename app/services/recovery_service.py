"""Recover the queue after a crash or restart."""
from __future__ import annotations

from ..database.repositories import Tasks


def recover(tasks: Tasks) -> dict:
    """Tasks left mid-flight go back to the queue. yt-dlp resumes from its .part files.

    Returns counts so the UI can show a 'resumed N downloads' banner.
    """
    stuck = tasks.list(("downloading", "analyzing", "merging", "converting", "embedding"))
    for t in stuck:
        tasks.update(t["id"], status="queued", speed=None, eta=None)
    return {"requeued": len(stuck), "paused_kept": len(tasks.list(("paused",)))}
