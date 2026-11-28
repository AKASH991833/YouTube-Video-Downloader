from __future__ import annotations

import subprocess
import sys


def post_action_command(action: str) -> list[str] | None:
    """Argument lists for post-download actions. Exit/shutdown are applied by the UI after a cancellable countdown."""
    if action == "sleep":
        if sys.platform == "win32":
            return ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]
        return None
    if action == "shutdown":
        if sys.platform == "win32":
            return ["shutdown", "/s", "/t", "0"]
        return ["shutdown", "-h", "now"]
    return None


def run_post_action(command: list[str]) -> bool:
    try:
        subprocess.Popen(command)  # noqa: S603 - fixed argument list, no user input
        return True
    except OSError:
        return False
