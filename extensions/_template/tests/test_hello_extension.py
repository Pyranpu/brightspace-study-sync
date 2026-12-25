"""Smoke tests for the BSS extension starter template."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

EXT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EXT_DIR.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(EXT_DIR / "scripts"))

import extension_registry as er  # noqa: E402
import hello_extension as he  # noqa: E402


class TemplateExtensionTests(unittest.TestCase):
    def test_manifest_validates(self) -> None:
        ok, errors, manifest = er.validate_extension_manifest(EXT_DIR)
        self.assertTrue(ok, errors)
        self.assertEqual(manifest["id"], "template-hello")

    def test_mcp_hello_counts_primary_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cdir = Path(td)
            manifest = {
                "items": {
                    "1": {"is_primary_source": True, "status": "downloaded"},
                    "2": {"is_primary_source": True, "status": "excluded_assessment"},
                    "3": {"is_primary_source": False, "status": "downloaded"},
                }
            }
            (cdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            res = he.mcp_hello({"course_dir": str(cdir)})
            self.assertTrue(res["ok"])
            self.assertEqual(res["primary_source_count"], 1)


if __name__ == "__main__":
    unittest.main()
