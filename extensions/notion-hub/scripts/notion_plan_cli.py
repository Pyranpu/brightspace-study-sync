#!/usr/bin/env python3
"""Thin CLI wrapper delegating notion-plan to repo root scripts/course_sync.py.

Pure Python 3.10+ standard library only.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def find_repo_root(start: Path | None = None) -> Path:
    """Walk upward from this script to locate the BSS repo root containing plugin.json."""
    origin = (start or Path(__file__).resolve()).resolve()
    search_dirs = (origin, *origin.parents) if origin.is_dir() else origin.parents
    for parent in search_dirs:
        if (parent / "plugin.json").is_file() and (parent / "scripts" / "course_sync.py").is_file():
            return parent
    raise FileNotFoundError(
        f"Could not locate brightspace-study-sync repository root (plugin.json) above {origin}."
    )


def main(argv: list[str] | None = None) -> int:
    """Forward CLI arguments to `scripts/course_sync.py notion-plan`."""
    try:
        repo_root = find_repo_root()
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    course_sync_path = repo_root / "scripts" / "course_sync.py"
    forwarded = list(sys.argv[1:] if argv is None else argv)
    proc = subprocess.run([sys.executable, str(course_sync_path), "notion-plan", *forwarded])
    return int(proc.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
