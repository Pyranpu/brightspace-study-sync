# v0.7.3 compatibility shim -> extensions/style-linter/scripts/style_linter.py; planned removal in v1.0.0
"""Compatibility shim forwarding imports and CLI calls to the style-linter extension."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_CANONICAL_PATH = (
    Path(__file__).resolve().parent.parent
    / "extensions"
    / "style-linter"
    / "scripts"
    / "style_linter.py"
)
_SPEC = importlib.util.spec_from_file_location("_bss_ext_style_linter_impl", _CANONICAL_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(f"Could not load canonical style_linter module from {_CANONICAL_PATH}")

_IMPL = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _IMPL
_SPEC.loader.exec_module(_IMPL)

_SKIP_ATTRS = frozenset(
    {"__name__", "__file__", "__loader__", "__spec__", "__package__", "__cached__", "__builtins__"}
)
for _attr, _value in vars(_IMPL).items():
    if _attr not in _SKIP_ATTRS:
        globals()[_attr] = _value

if __name__ == "__main__":
    raise SystemExit(main())  # type: ignore[name-defined]
