"""Unit tests for scripts/style_linter.py and study_panel_mcp style integration."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import style_linter  # noqa: E402
import study_panel_mcp  # noqa: E402


class StyleLinterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="bss_style_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_fix_dashes_preserves_numeric_ranges(self) -> None:
        fixed, count = style_linter.fix_dashes("Range 10\u201320 kPa \u2013 typical \u2014 verified")
        self.assertEqual(fixed, "Range 10\u201320 kPa, typical, verified")
        self.assertEqual(count, 2)

    def test_clean_prose_scores_100(self) -> None:
        text = (
            "# Soil Mechanics Notes\n\n"
            "Effective stress controls shear strength in saturated clays. "
            "When pore water pressure rises quickly under undrained loading, shear resistance drops.\n\n"
            "```python\n"
            "# delve tapestry \u2014 ignored inside code fence\n"
            "```\n\n"
            "Range 10\u201320 kPa is typical for soft clay.\n"
        )
        res = style_linter.lint_style(text)
        self.assertEqual(res["style_score"], 100)
        self.assertEqual(res["style_status"], "ok")
        self.assertEqual(res["findings_count"], 0)
        self.assertEqual(res["style_fix_prompt"], "")

    def test_flags_buzzwords_dashes_and_builds_quote_locked_prompt(self) -> None:
        text = (
            "It is important to note that we must delve into this tapestry \u2014 "
            "it is not just theory, but also a pivotal framework.\n"
        )
        res = style_linter.lint_style(text, source_name="lecture1.md")
        self.assertLess(res["style_score"], 80)
        self.assertIn(res["style_status"], ("warn", "danger"))
        rules = {f["rule"] for f in res["findings"]}
        self.assertIn("dash_clause_break", rules)
        self.assertIn("banned_phrase", rules)
        self.assertIn("contrast_not_just", rules)
        self.assertIn("Hard Locks:", res["style_fix_prompt"])
        self.assertIn("lecture1.md", res["style_fix_prompt"])
        self.assertIn("Line 1", res["style_fix_prompt"])

    def test_course_voice_card_overrides_default(self) -> None:
        course_dir = self.tmp / "CVG4001"
        (course_dir / "style-guides").mkdir(parents=True)
        (course_dir / "style-guides" / "voice_card.md").write_text(
            "# Banned Phrases\n"
            "- game-changer, robust solution\n"
            "# Preferred Tone\n"
            "- Direct engineering prose\n"
            "max_sentence_words: 24\n",
            encoding="utf-8",
        )
        res = style_linter.lint_style(
            "This robust solution is a game-changer for laboratory testing.\n",
            course_dir=course_dir,
        )
        self.assertTrue(res["voice_card_active"])
        self.assertEqual(res["voice_card_scope"], "course")
        matches = {f["match"] for f in res["findings"] if f["rule"] == "banned_phrase"}
        self.assertIn("game-changer", matches)
        self.assertIn("robust solution", matches)

    def test_compile_verify_tex_returns_additive_style_fields(self) -> None:
        tex_file = self.tmp / "sheet.tex"
        tex_file.write_text(
            "\\documentclass{article}\n\\begin{document}\n"
            "We must delve into this pivotal topic \u2014 see Equation 1.\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        res = study_panel_mcp._tool_app_compile_verify({"file_path": str(tex_file)})
        payload = res["structuredContent"]
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["file_type"], "tex")
        self.assertIn("style_score", payload)
        self.assertIn("style_status", payload)
        self.assertIn("style_fix_prompt", payload)
        self.assertLess(payload["style_score"], 100)
        self.assertGreaterEqual(payload["style_findings_count"], 2)


if __name__ == "__main__":
    unittest.main()
