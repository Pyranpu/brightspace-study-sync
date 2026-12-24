# v0.7.3 compatibility shim -> extensions/study-compilers/scripts/compile_study_guide.py; planned removal in v1.0.0
"""Compatibility shim redirecting to extensions/study-compilers/scripts/compile_study_guide.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

_TARGET = (
    Path(__file__).resolve().parent.parent
    / "extensions"
    / "study-compilers"
    / "scripts"
    / "compile_study_guide.py"
)
_MOD_NAME = "_bss_ext_study_compilers_compile_study_guide"

_spec = importlib.util.spec_from_file_location(_MOD_NAME, _TARGET)
if _spec is None or _spec.loader is None:
    raise ImportError(f"Cannot load canonical module at {_TARGET}")
_mod = importlib.util.module_from_spec(_spec)
sys.modules[_MOD_NAME] = _mod
_spec.loader.exec_module(_mod)

for _k, _v in _mod.__dict__.items():
    if _k not in ("__name__", "__package__", "__spec__", "__loader__", "__cached__", "__file__"):
        globals()[_k] = _v

if __name__ != "__main__" and __name__ in sys.modules:
    sys.modules[__name__] = _mod

if __name__ == "__main__":
    raise SystemExit(_mod.main())
