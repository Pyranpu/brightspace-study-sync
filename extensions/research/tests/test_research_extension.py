"""Extension-level tests for the official research extension (BSS v0.7.3)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

EXT_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = EXT_ROOT.parent.parent
CORE_SCRIPTS_DIR = REPO_ROOT / "scripts"
EXT_SCRIPTS_DIR = EXT_ROOT / "scripts"

if str(CORE_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_SCRIPTS_DIR))

import extension_registry  # noqa: E402


def _load_isolated(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ResearchExtensionTests(unittest.TestCase):
    def test_manifest_is_valid_and_locked_to_v073(self) -> None:
        ok, errors, manifest = extension_registry.validate_extension_manifest(EXT_ROOT)
        self.assertTrue(ok, f"Manifest errors: {errors}")
        self.assertEqual(manifest["schema_version"], "1.0")
        self.assertEqual(manifest["id"], "research")
        self.assertEqual(manifest["version"], "0.8.0")
        self.assertEqual(manifest["category"], "research")
        self.assertEqual(manifest["tier"], "first_party")
        self.assertTrue(manifest["default_enabled"])

        cmd_names = {c["name"] for c in manifest["cli_commands"]}
        self.assertEqual(cmd_names, {"paper-fetch", "research-pipeline", "zotero-sync"})

        contract = manifest["workspace_contract"]
        self.assertTrue(contract["respects_strictness"])
        self.assertTrue(contract["notebooklm_isolated"])

        cards = manifest.get("panel_cards", [])
        self.assertTrue(cards)
        for card in cards:
            self.assertIn(card["slot"], {"research", "launcher"})

    def test_shims_register_canonical_modules_and_preserve_attributes(self) -> None:
        import paper_fetch
        import research_pipeline
        import zotero_sync

        self.assertEqual(paper_fetch.SCI_SOURCE_CHAIN, ())
        self.assertTrue(callable(paper_fetch.fetch_papers))
        self.assertTrue(callable(paper_fetch.validate_downloaded_file))
        self.assertEqual(
            Path(sys.modules["paper_fetch"].__file__).resolve(),
            (EXT_SCRIPTS_DIR / "paper_fetch.py").resolve(),
        )

        self.assertTrue(callable(research_pipeline.build_retrieve_plan))
        self.assertTrue(callable(research_pipeline.run_deep_research))
        self.assertEqual(research_pipeline.REPO_ROOT.resolve(), REPO_ROOT.resolve())
        self.assertEqual(
            Path(sys.modules["research_pipeline"].__file__).resolve(),
            (EXT_SCRIPTS_DIR / "research_pipeline.py").resolve(),
        )

        self.assertEqual(zotero_sync.DEFAULT_ZOTERO_ENDPOINT, "http://127.0.0.1:23119/api")
        self.assertTrue(callable(zotero_sync.emit_word_citation_xml))
        self.assertEqual(
            Path(sys.modules["zotero_sync"].__file__).resolve(),
            (EXT_SCRIPTS_DIR / "zotero_sync.py").resolve(),
        )

    def test_canonical_research_pipeline_resolves_repo_root(self) -> None:
        direct = _load_isolated(
            EXT_SCRIPTS_DIR / "research_pipeline.py",
            "_bss_test_direct_research_pipeline",
        )
        self.assertEqual(direct.REPO_ROOT.resolve(), REPO_ROOT.resolve())
        self.assertEqual(direct.DISCOVERY_QUARANTINE_CATEGORY, "03-Discovery-Reports")

    def test_direct_and_shim_cli_help_exit_zero(self) -> None:
        for script_name in ("paper_fetch.py", "research_pipeline.py", "zotero_sync.py"):
            for target in (EXT_SCRIPTS_DIR / script_name, CORE_SCRIPTS_DIR / script_name):
                proc = subprocess.run(
                    [sys.executable, str(target), "--help"],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"--help failed for {target}: stderr={proc.stderr}",
                )
                self.assertIn("usage:", proc.stdout.lower())

    def test_extension_files_have_no_em_or_en_dashes(self) -> None:
        manifest_text = (EXT_ROOT / "extension.json").read_text(encoding="utf-8")
        json.loads(manifest_text)
        targets = [
            EXT_ROOT / "extension.json",
            EXT_ROOT / "README.md",
            EXT_ROOT / "tests" / "test_research_extension.py",
            CORE_SCRIPTS_DIR / "paper_fetch.py",
            CORE_SCRIPTS_DIR / "research_pipeline.py",
            CORE_SCRIPTS_DIR / "zotero_sync.py",
        ]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"Found em dash in {path}")
            self.assertNotIn("\u2013", text, f"Found en dash in {path}")

    def test_paper_fetch_sci_source_chain_stays_empty(self) -> None:
        direct = _load_isolated(
            EXT_SCRIPTS_DIR / "paper_fetch.py",
            "_bss_test_direct_paper_fetch",
        )
        self.assertEqual(direct.SCI_SOURCE_CHAIN, ())


if __name__ == "__main__":
    unittest.main()
