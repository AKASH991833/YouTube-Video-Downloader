"""Verify bundled tools against dependencies/manifest.json and print versions. Exit 1 on any problem."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import dependency_service as deps  # noqa: E402


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "dependencies"
    bad = 0
    for name, ok, why in deps.verify_manifest(root / "manifest.json", root):
        print(f"{'OK  ' if ok else 'FAIL'} {name}: {why}")
        bad += not ok
    for t in deps.check_all(str(root)):
        print(f"{'OK  ' if t.ok else 'FAIL'} {t.name}: {t.version or t.detail}")
        bad += not t.ok
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
