#!/usr/bin/env python3
"""Starter extension script demonstrating CLI and MCP handlers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def count_primary_sources(course_dir: Path) -> int:
    manifest_path = course_dir / "manifest.json"
    if not manifest_path.is_file():
        return 0
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    items = data.get("items") or {}
    return sum(
        1
        for item in items.values()
        if isinstance(item, dict)
        and item.get("is_primary_source") is True
        and item.get("status") != "excluded_assessment"
    )


def mcp_hello(args: dict[str, Any]) -> dict[str, Any]:
    raw_dir = str(args.get("course_dir") or "").strip()
    count = count_primary_sources(Path(raw_dir).expanduser()) if raw_dir else 0
    return {
        "ok": True,
        "message": "Hello from BSS extension template.",
        "primary_source_count": count,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Starter BSS extension CLI.")
    parser.add_argument("--course-dir", default="", help="Optional course directory.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args(argv)
    payload = mcp_hello({"course_dir": args.course_dir})
    if args.json:
        print(json.dumps(payload, ensure_ascii=True))
    else:
        print(f"{payload['message']} Primary sources: {payload['primary_source_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
