"""Unit tests for BSS-021 AI Disclosure Logger (scripts/methodology_log.py)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import methodology_log  # noqa: E402


class MethodologyLogTests(unittest.TestCase):
    def _make_course(self, root: Path, code: str = "CVG5175") -> Path:
        cdir = root / "CVG5175"
        (cdir / "sources" / "01-Base-Papers").mkdir(parents=True)
        (cdir / "notes").mkdir(parents=True)
        (cdir / "course_config.json").write_text(
            json.dumps({"course_code": code, "strictness_level": "level_2_research"}),
            encoding="utf-8",
        )
        return cdir

    def test_resolves_workspace_paths_and_creates_then_appends_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cdir = self._make_course(Path(tmp), code="CVG5175")
            nested = cdir / "notes"

            payload1 = {
                "workspacePaths": [str(nested)],
                "tool_name": "Write",
                "tools_used": ["NotebookLM", "OpenAlex"],
                "model": "gemini-2.5-pro",
                "stage": "Literature Synthesis",
                "prompt_summary": "Drafted section 2 outline from primary papers",
                "verification_notes": "Checked equations against Fredlund & Rahardjo (1993).",
            }
            log_path = methodology_log.append_methodology_log(
                payload1, timestamp="2026-12-15T18:30:00Z"
            )
            self.assertEqual(log_path, cdir / "methodology_log.md")
            self.assertTrue(log_path.is_file())

            text1 = log_path.read_text(encoding="utf-8")
            self.assertEqual(text1.count("# AI Methodology and Disclosure Log (uOttawa Academic Regulation A-4)"), 1)
            self.assertIn("2026-12-15T18:30:00Z | CVG5175 | Literature Synthesis", text1)
            self.assertIn("NotebookLM, OpenAlex, Write, model: gemini-2.5-pro", text1)
            self.assertIn("**Workflow Stage:** Literature Synthesis", text1)
            self.assertIn("**Human Verification / Intellectual Ownership:** Checked equations against Fredlund & Rahardjo (1993).", text1)
            self.assertIn("**Scope and Limits:**", text1)

            # Append second entry; header must not be duplicated
            payload2 = {
                "workspacePaths": [str(cdir)],
                "tool_name": "Edit",
                "stage": "Final Verification",
                "summary": "Verified citation DOIs",
            }
            methodology_log.append_methodology_log(payload2, timestamp="2026-12-15T19:00:00Z")
            text2 = log_path.read_text(encoding="utf-8")
            self.assertEqual(text2.count("# AI Methodology and Disclosure Log (uOttawa Academic Regulation A-4)"), 1)
            self.assertIn("2026-12-15T18:30:00Z | CVG5175 | Literature Synthesis", text2)
            self.assertIn("2026-12-15T19:00:00Z | CVG5175 | Final Verification", text2)

    def test_resolves_cwd_ancestor_and_explicit_course_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cdir = self._make_course(Path(tmp), code="GNG5301")
            sub = cdir / "sources" / "01-Base-Papers"

            found_cwd = methodology_log.resolve_course_dir({"cwd": str(sub)})
            self.assertEqual(found_cwd, cdir)

            found_explicit = methodology_log.resolve_course_dir({}, explicit_course_dir=str(sub))
            self.assertEqual(found_explicit, cdir)

    def test_no_course_folder_is_graceful_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bare = Path(tmp) / "plain_dir"
            bare.mkdir()
            res = methodology_log.append_methodology_log({"cwd": str(bare)})
            self.assertIsNone(res)
            self.assertFalse((bare / "methodology_log.md").exists())

    def test_malformed_and_empty_stdin_exit_zero_quietly(self) -> None:
        script = str(SCRIPTS_DIR / "methodology_log.py")
        for bad_stdin in ("", "   ", "{not valid json", "[1, 2, 3]"):
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", script],
                input=bad_stdin,
                text=True,
                capture_output=True,
                cwd=tempfile.gettempdir(),
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"Failed for stdin={bad_stdin!r}")
            self.assertEqual(proc.stdout, "")
            self.assertEqual(proc.stderr, "")

    def test_windows_utf8_and_ensure_ascii_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cdir = self._make_course(Path(tmp), code="CVG5175 - \u00c9tude")
            payload = {
                "cwd": str(cdir),
                "tools_used": ["NotebookLM"],
                "model": "claude-sonnet",
                "stage": "R\u00e9daction",
                "prompt_summary": "V\u00e9rification des param\u00e8tres hydrom\u00e9caniques",
                "verification_notes": "Valid\u00e9 par l'\u00e9tudiant.",
            }
            script = str(SCRIPTS_DIR / "methodology_log.py")
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", script, "--json"],
                input=json.dumps(payload, ensure_ascii=False),
                text=True,
                encoding="utf-8",
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertEqual(proc.stderr, "")
            # stdout must be pure ASCII (ensure_ascii=True)
            self.assertTrue(proc.stdout.isascii(), msg=f"Non-ASCII stdout: {proc.stdout!r}")
            parsed = json.loads(proc.stdout)
            self.assertTrue(parsed["logged"])

            log_text = (cdir / "methodology_log.md").read_text(encoding="utf-8")
            self.assertIn("CVG5175 - \u00c9tude", log_text)
            self.assertIn("V\u00e9rification des param\u00e8tres hydrom\u00e9caniques", log_text)
            self.assertIn("Valid\u00e9 par l'\u00e9tudiant.", log_text)

    def test_no_em_or_en_dashes_in_created_files(self) -> None:
        for path in (SCRIPTS_DIR / "methodology_log.py", Path(__file__)):
            content = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", content, msg=f"Em-dash found in {path}")
            self.assertNotIn("\u2013", content, msg=f"En-dash found in {path}")


if __name__ == "__main__":
    unittest.main()
