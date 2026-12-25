#!/usr/bin/env python3
# v0.7.3 compatibility shim -> extensions/research/scripts/paper_fetch.py; planned removal in v1.0.0
"""Compatibility shim forwarding paper_fetch to the bundled research extension."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
_TARGET_PATH = _REPO_ROOT / "extensions" / "research" / "scripts" / "paper_fetch.py"

_MOD_NAME = __name__ if __name__ != "__main__" else "_bss_research_paper_fetch_shim"
_SPEC = importlib.util.spec_from_file_location(_MOD_NAME, _TARGET_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(f"Unable to load compatibility shim target: {_TARGET_PATH}")

_MODULE = importlib.util.module_from_spec(_SPEC)
if __name__ != "__main__":
    sys.modules[__name__] = _MODULE
_SPEC.loader.exec_module(_MODULE)
globals().update({k: v for k, v in _MODULE.__dict__.items() if k != "__name__"})

if __name__ == "__main__":
    raise SystemExit(_MODULE.main())
