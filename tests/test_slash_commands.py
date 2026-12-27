#!/usr/bin/env python3
"""Automated post-split BSS-042 audit of all surviving slash commands."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
CLAUDE_SKILLS_DIR = REPO_ROOT / "extensions" / "claude-code" / "skills"
SCRIPTS_DIR = REPO_ROOT / "scripts"

SCRIPT_REF_RE = re.compile(r"scripts/([A-Za-z0-9_]+\.py)")
MOVED_REFS = (
    "notion-hub",
    "build-course-style",
    "gemini-refine",
    "gemini-sync",
    "pipeline-sync",
    "paper_fetch.py",
    "research_pipeline.py",
    "zotero_sync.py",
    "style_linter.py",
    "methodology_log.py",
    "setupfull paper",
)


def _parse_frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return meta
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return {}


class SlashCommandsAuditTests(unittest.TestCase):
    def test_all_skills_frontmatter_and_guardrails(self) -> None:
        core_skills = sorted(SKILLS_DIR.glob("*/SKILL.md"))
        claude_skills = sorted(CLAUDE_SKILLS_DIR.glob("*/SKILL.md"))
        self.assertGreaterEqual(len(core_skills), 8)
        self.assertEqual(len(claude_skills), 4)
        for path in [*core_skills, *claude_skills]:
            text = path.read_text(encoding="utf-8")
            rel = path.relative_to(REPO_ROOT).as_posix()
            meta = _parse_frontmatter(text)
            self.assertTrue(meta.get("name"), f"{rel}: missing frontmatter name")
            self.assertTrue(meta.get("description"), f"{rel}: missing frontmatter description")
            self.assertNotIn("\u2014", text, f"{rel}: contains em dash")
            self.assertNotIn("\u2013", text, f"{rel}: contains en dash")
            for idx, line in enumerate(text.splitlines(), 1):
                low = line.lower()
                if "never say" in low or "yaml frontmatter" in low:
                    continue
                self.assertNotIn("on Line 1", line, f"{rel}:{idx}: stale 'on Line 1' phrasing")
            self.assertNotIn(
                "~/Documents/Brightspace-Courses",
                text,
                f"{rel}: stale upfront ~/Documents/Brightspace-Courses default",
            )
            self.assertNotIn(
                "$HOME/Documents/Brightspace-Courses",
                text,
                f"{rel}: stale upfront $HOME/Documents/Brightspace-Courses default",
            )
            for moved in MOVED_REFS:
                self.assertNotIn(
                    moved,
                    text,
                    f"{rel}: dangling reference to moved module '{moved}'",
                )
            for match in SCRIPT_REF_RE.finditer(text):
                script_name = match.group(1)
                script_path = SCRIPTS_DIR / script_name
                if not script_path.is_file():
                    ext_matches = list((REPO_ROOT / "extensions").glob(f"*/scripts/{script_name}"))
                    self.assertTrue(
                        ext_matches,
                        f"{rel}: references missing script scripts/{script_name}",
                    )


if __name__ == "__main__":
    unittest.main()
