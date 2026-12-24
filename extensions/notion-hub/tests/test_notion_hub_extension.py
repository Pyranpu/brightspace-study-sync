"""Unit tests for the bundled notion-hub extension."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

EXT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EXT_DIR.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import extension_registry as er  # noqa: E402


def _load_notion_plan_cli():
    script_path = EXT_DIR / "scripts" / "notion_plan_cli.py"
    spec = importlib.util.spec_from_file_location("notion_plan_cli_ext", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class NotionHubExtensionTests(unittest.TestCase):
    def test_manifest_validates(self) -> None:
        ok, errors, manifest = er.validate_extension_manifest(EXT_DIR)
        self.assertTrue(ok, errors)
        self.assertEqual(manifest["id"], "notion-hub")
        self.assertEqual(manifest["version"], "0.7.5")
        self.assertEqual(manifest["category"], "integration")
        self.assertEqual(manifest["tier"], "first_party")
        self.assertTrue(manifest["default_enabled"])
        self.assertTrue(manifest["workspace_contract"]["respects_strictness"])
        self.assertTrue(manifest["workspace_contract"]["notebooklm_isolated"])
        self.assertEqual(manifest["skills"], ["skills/notion-hub"])
        self.assertEqual(manifest["cli_commands"][0]["name"], "notion-plan")
        self.assertEqual(manifest["cli_commands"][0]["script"], "scripts/notion_plan_cli.py")
        self.assertEqual(manifest["panel_cards"][0]["slot"], "launcher")

    def test_find_repo_root_locates_plugin_json(self) -> None:
        mod = _load_notion_plan_cli()
        found = mod.find_repo_root()
        self.assertEqual(found.resolve(), REPO_ROOT.resolve())
        self.assertTrue((found / "plugin.json").is_file())
        self.assertTrue((found / "scripts" / "course_sync.py").is_file())

    def test_cli_help_delegates_to_course_sync(self) -> None:
        script_path = EXT_DIR / "scripts" / "notion_plan_cli.py"
        proc = subprocess.run(
            [sys.executable, str(script_path), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--course-dir", proc.stdout)
        self.assertIn("--courses-root", proc.stdout)

    def test_skill_copy_matches_root_skill(self) -> None:
        ext_skill = EXT_DIR / "skills" / "notion-hub" / "SKILL.md"
        root_skill = REPO_ROOT / "skills" / "notion-hub" / "SKILL.md"
        self.assertTrue(ext_skill.is_file())
        self.assertEqual(
            ext_skill.read_text(encoding="utf-8"),
            root_skill.read_text(encoding="utf-8"),
        )

    def test_docs_and_manifest_have_no_em_or_en_dashes(self) -> None:
        for rel in ("README.md", "extension.json", "scripts/notion_plan_cli.py"):
            content = (EXT_DIR / rel).read_text(encoding="utf-8")
            self.assertNotIn("\u2014", content, f"em dash found in {rel}")
            self.assertNotIn("\u2013", content, f"en dash found in {rel}")


if __name__ == "__main__":
    unittest.main()
