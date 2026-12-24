# v0.7.3 compatibility shim -> extensions/dev-pipeline/scripts/pipeline_sync.py; planned removal in v1.0.0.
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

_CANONICAL_PATH = (
    Path(__file__).resolve().parent.parent
    / "extensions"
    / "dev-pipeline"
    / "scripts"
    / "pipeline_sync.py"
)
_SPEC = importlib.util.spec_from_file_location(
    "_bss_ext_dev_pipeline_pipeline_sync",
    _CANONICAL_PATH,
)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(f"Cannot load canonical module from {_CANONICAL_PATH}")
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _MODULE
_SPEC.loader.exec_module(_MODULE)

_SKIP_META = {"__name__", "__package__", "__spec__", "__loader__", "__file__", "__cached__"}
for _k, _v in _MODULE.__dict__.items():
    if _k not in _SKIP_META:
        globals()[_k] = _v

if __name__ == "__main__":
    raise SystemExit(_MODULE.main())
