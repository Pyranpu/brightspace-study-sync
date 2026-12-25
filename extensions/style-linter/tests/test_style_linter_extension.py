"""Unit tests for the bundled style-linter extension and v0.7.3 shim."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EXT_DIR.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import extension_registry as er  # noqa: E402
import style_linter as shim_linter  # noqa: E402


class StyleLinterExtensionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="bss_style_ext_"))
        self.state_file = self.tmp / "extensions_state.json"

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_manifest_validates(self) -> None:
        ok, errors, manifest = er.validate_extension_manifest(EXT_DIR)
        self.assertTrue(ok, errors)
        self.assertEqual(manifest["id"], "style-linter")
        self.assertEqual(manifest["version"], "0.8.0")
        self.assertEqual(manifest["category"], "study")
        self.assertEqual(manifest["tier"], "first_party")
        self.assertTrue(manifest["default_enabled"])
        self.assertTrue(manifest["workspace_contract"]["notebooklm_isolated"])
        self.assertEqual(manifest["cli_commands"][0]["name"], "style-lint")
        self.assertEqual(manifest["mcp_tools"][0]["name"], "ext_style_lint")
        self.assertEqual(manifest["mcp_tools"][0]["handler"], "mcp_lint_style")
        self.assertEqual(manifest["panel_cards"][0]["slot"], "launcher")

    def test_shim_exposes_canonical_api_and_repo_root(self) -> None:
        for attr in (
            "lint_style",
            "lint_file",
            "mcp_lint_style",
            "resolve_voice_card",
            "voice_card_summary",
            "fix_dashes",
            "_find_repo_root",
        ):
            self.assertTrue(hasattr(shim_linter, attr), f"Missing shim attribute: {attr}")
        found_root = shim_linter._find_repo_root()
        self.assertEqual(found_root.resolve(), REPO_ROOT.resolve())
        self.assertTrue((found_root / "plugin.json").is_file())

    def test_mcp_tool_invocation_text_and_file(self) -> None:
        res_text = er.invoke_mcp_tool(
            "ext_style_lint",
            {"text": "We must delve into this pivotal topic.", "source_name": "note.md"},
            repo_root=REPO_ROOT,
            user_root=self.tmp / "empty_user_ext",
            state_file=self.state_file,
        )
        self.assertLess(res_text["style_score"], 100)
        self.assertIn("note.md", res_text["style_fix_prompt"])

        tex_path = self.tmp / "draft.tex"
        tex_path.write_text(
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "% delve tapestry ignored\n"
            "Soil shear strength governs slope stability.\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        res_file = er.invoke_mcp_tool(
            "ext_style_lint",
            {"file_path": str(tex_path), "course_dir": str(self.tmp)},
            repo_root=REPO_ROOT,
            user_root=self.tmp / "empty_user_ext",
            state_file=self.state_file,
        )
        self.assertEqual(res_file["style_score"], 100)
        self.assertEqual(res_file["findings_count"], 0)

    def test_mcp_lint_style_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            shim_linter.mcp_lint_style({})
        with self.assertRaises(PermissionError):
            shim_linter.mcp_lint_style({"file_path": str(self.tmp / "missing.tex")})
        with self.assertRaises(FileNotFoundError):
            shim_linter.mcp_lint_style(
                {"file_path": str(self.tmp / "missing.tex"), "course_dir": str(self.tmp)}
            )

    def test_cli_help_and_json_execution(self) -> None:
        script_path = EXT_DIR / "scripts" / "style_linter.py"
        help_proc = subprocess.run(
            [sys.executable, str(script_path), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertIn("--input", help_proc.stdout)

        sample = self.tmp / "sample.tex"
        sample.write_text(
            "\\textbf{This is a pivotal claim.}\n",
            encoding="utf-8",
        )
        run_proc = subprocess.run(
            [sys.executable, str(script_path), "--input", str(sample), "--json"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(run_proc.returncode, 0, run_proc.stderr)
        payload = json.loads(run_proc.stdout)
        self.assertEqual(payload["findings"][0]["line"], 1)
        self.assertEqual(payload["findings"][0]["match"], "pivotal")

    def test_docs_and_manifest_have_no_em_or_en_dashes(self) -> None:
        for rel in ("README.md", "extension.json"):
            content = (EXT_DIR / rel).read_text(encoding="utf-8")
            self.assertNotIn("\u2014", content, f"em dash found in {rel}")
            self.assertNotIn("\u2013", content, f"en dash found in {rel}")


if __name__ == "__main__":
    unittest.main()
