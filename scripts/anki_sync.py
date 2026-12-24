#!/usr/bin/env python3
# v0.7.3 compatibility shim -> extensions/anki/scripts/anki_sync.py; planned removal in v1.0.0
"""Compatibility shim forwarding scripts.anki_sync to the bundled Anki extension."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_CANONICAL_PATH = (
    Path(__file__).resolve().parent.parent / "extensions" / "anki" / "scripts" / "anki_sync.py"
)
_SPEC = importlib.util.spec_from_file_location("_bss_ext_anki_sync_canonical", _CANONICAL_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(f"Unable to load canonical module at {_CANONICAL_PATH}")

_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _MOD
_SPEC.loader.exec_module(_MOD)

_SKIP_ATTRS = frozenset(
    {"__name__", "__doc__", "__package__", "__loader__", "__spec__", "__file__", "__cached__", "__builtins__"}
)
for _attr, _val in _MOD.__dict__.items():
    if _attr not in _SKIP_ATTRS:
        globals()[_attr] = _val

if __name__ == "__main__":
    raise SystemExit(main())
