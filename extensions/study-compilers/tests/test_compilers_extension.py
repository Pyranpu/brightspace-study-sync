"""Extension validation, shim parity, and CLI smoke tests for study-compilers."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import subprocess
import sys
import unittest


def _find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in (here.parent, *here.parents):
        if (candidate / "plugin.json").is_file():
            return candidate
    return Path(__file__).resolve().parents[3]


REPO_ROOT = _find_repo_root()
EXT_ROOT = REPO_ROOT / "extensions" / "study-compilers"
SCRIPTS_DIR = REPO_ROOT / "scripts"
EXT_SCRIPTS_DIR = EXT_ROOT / "scripts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import extension_registry  # noqa: E402


class StudyCompilersExtensionTests(unittest.TestCase):
    def test_manifest_valid_and_locked_to_073(self) -> None:
        ok, errors, manifest = extension_registry.validate_extension_manifest(EXT_ROOT)
        self.assertTrue(ok, f"Manifest validation failed: {errors}")
        self.assertEqual(manifest["schema_version"], "1.0")
        self.assertEqual(manifest["id"], "study-compilers")
        expected_version = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(manifest["version"], expected_version)
        self.assertEqual(manifest["category"], "compiler")
        self.assertEqual(manifest["tier"], "first_party")
        self.assertTrue(manifest["default_enabled"])
        self.assertEqual(
            manifest.get("workspace_contract"),
            {"respects_strictness": True, "notebooklm_isolated": True},
        )
        cmd_names = [c["name"] for c in manifest.get("cli_commands", [])]
        self.assertEqual(
            cmd_names,
            ["compile-study-guide", "pdf-slide-indexer", "diff-docx", "docx-visual-qa"],
        )
        self.assertIn("skills/interactive-excel-walkthrough", manifest.get("skills", []))
        self.assertTrue((EXT_ROOT / "skills" / "interactive-excel-walkthrough" / "SKILL.md").is_file())
        for card in manifest.get("panel_cards", []):
            self.assertEqual(card.get("slot"), "launcher")

    def test_shim_comments_and_parity(self) -> None:
        expected_symbols = {
            "compile_study_guide": ("latex_to_omml", "compile_study_guide", "lint_uottawa_exam_compliance", "main"),
            "pdf_slide_indexer": ("detect_2up_layout", "index_pdf_slides", "check_dependencies", "main"),
            "diff_docx": ("extract_docx_paragraphs", "diff_paragraphs", "render_html_report", "main"),
        }
        for mod_name, symbols in expected_symbols.items():
            shim_path = SCRIPTS_DIR / f"{mod_name}.py"
            canonical_path = EXT_SCRIPTS_DIR / f"{mod_name}.py"
            self.assertTrue(shim_path.is_file(), f"Missing shim: {shim_path}")
            self.assertTrue(canonical_path.is_file(), f"Missing canonical script: {canonical_path}")

            shim_text = shim_path.read_text(encoding="utf-8")
            self.assertIn(
                f"# v0.7.3 compatibility shim -> extensions/study-compilers/scripts/{mod_name}.py; planned removal in v1.0.0",
                shim_text,
            )

            shim_mod = importlib.import_module(mod_name)
            for sym in symbols:
                self.assertTrue(hasattr(shim_mod, sym), f"{mod_name} shim missing symbol {sym}")

    def test_declared_cli_scripts_help_exit_zero(self) -> None:
        manifest = json.loads((EXT_ROOT / "extension.json").read_text(encoding="utf-8"))
        for cmd in manifest["cli_commands"]:
            script_path = EXT_ROOT / cmd["script"]
            proc = subprocess.run(
                [sys.executable, str(script_path), "--help"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"--help failed for {cmd['name']} ({script_path}): stderr={proc.stderr}",
            )
            self.assertTrue(proc.stdout.strip(), f"Empty --help stdout for {cmd['name']}")

    def test_shim_cli_help_exit_zero(self) -> None:
        for mod_name in ("compile_study_guide", "pdf_slide_indexer", "diff_docx"):
            shim_path = SCRIPTS_DIR / f"{mod_name}.py"
            proc = subprocess.run(
                [sys.executable, str(shim_path), "--help"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"--help failed for shim {shim_path}: stderr={proc.stderr}",
            )

    def test_no_em_or_en_dashes_in_extension_docs_and_shims(self) -> None:
        targets = [
            EXT_ROOT / "extension.json",
            EXT_ROOT / "README.md",
            EXT_ROOT / "tests" / "test_compilers_extension.py",
            SCRIPTS_DIR / "compile_study_guide.py",
            SCRIPTS_DIR / "pdf_slide_indexer.py",
            SCRIPTS_DIR / "diff_docx.py",
        ]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"Em dash found in {path}")
            self.assertNotIn("\u2013", text, f"En dash found in {path}")


if __name__ == "__main__":
    unittest.main()
