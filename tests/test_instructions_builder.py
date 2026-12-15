#!/usr/bin/env python3
"""Unit tests for modular Configure Chat instruction builder and Notebook Summary."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import instructions_builder as ib  # noqa: E402
from strictness import HARD_STOP_BANNER_L2, HARD_STOP_BANNER_L3  # noqa: E402


class InstructionsBuilderTests(unittest.TestCase):
    def _make_course_dir(
        self,
        tmp: str,
        *,
        config: dict | None = None,
        manifest: dict | None = None,
    ) -> Path:
        course_dir = Path(tmp) / "COURSE101"
        (course_dir / "style-guides").mkdir(parents=True, exist_ok=True)
        cfg = {
            "course_code": "CVG5161",
            "course_title": "Unsaturated Slope Stability",
            "strictness_level": "level_2_research",
        }
        if config:
            cfg.update(config)
        (course_dir / "course_config.json").write_text(json.dumps(cfg), encoding="utf-8")

        mf = manifest or {
            "items": {
                "base1": {
                    "active_for_query": True,
                    "is_primary_source": True,
                    "category": "01-Base-Papers",
                    "local_path": "sources/01-Base-Papers/base1.pdf",
                },
                "sec1": {
                    "active_for_query": True,
                    "is_primary_source": True,
                    "category": "02-Secondary-Sources",
                    "local_path": "sources/02-Secondary-Sources/sec1.pdf",
                },
                "disc1": {
                    "active_for_query": True,
                    "is_primary_source": False,
                    "is_discovery_quarantined": True,
                    "category": "03-Discovery-Reports",
                    "local_path": "sources/03-Discovery-Reports/deep.md",
                },
            }
        }
        (course_dir / "manifest.json").write_text(json.dumps(mf), encoding="utf-8")
        return course_dir

    def test_block_a_integrity_locks_anchors_and_unlock_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            course_dir = self._make_course_dir(tmp)
            cfg = json.loads((course_dir / "course_config.json").read_text(encoding="utf-8"))
            mf = json.loads((course_dir / "manifest.json").read_text(encoding="utf-8"))

            block_a_priv = ib.build_block_a(course_dir, cfg, mf, mode="private_course")
            for token in (
                "level_1_open",
                "level_2_research",
                "level_3_locked",
                "ELG/GNG5301",
                "GNG5301",
                "ITD7100",
                HARD_STOP_BANNER_L2,
                HARD_STOP_BANNER_L3,
                "Private Course Unlock Rule",
                "total_primary=2",
                "base_papers=1/1",
                "secondary_refereed=1/2",
                "quarantined_discovery=1",
            ):
                self.assertIn(token, block_a_priv)

            block_a_pub = ib.build_block_a(course_dir, cfg, mf, mode="public_demo_readonly")
            self.assertIn("Public Demo Unlock Rule", block_a_pub)

            with self.assertRaises(ValueError):
                ib.build_block_a(course_dir, cfg, mf, mode="invalid_mode")

    def test_block_b_study_profile_variants_and_defaults(self) -> None:
        default_b = ib.build_block_b({})
        self.assertIn("Default Academic Study Profile", default_b)
        self.assertIn("Pedagogy Rules", default_b)

        dict_b = ib.build_block_b(
            {
                "study_profile": {
                    "name": "Geotechnical Mechanism First",
                    "discipline": "Civil Engineering",
                    "pedagogy_rules": ["Derive suction stress from first principles."],
                    "assessment_focus": "Numerical SEEP/W verification",
                    "response_style": "Third-person technical prose",
                    "custom_rules": ["Always state boundary conditions."],
                }
            }
        )
        for token in (
            "Geotechnical Mechanism First",
            "Civil Engineering",
            "Derive suction stress from first principles.",
            "Numerical SEEP/W verification",
            "Third-person technical prose",
            "Always state boundary conditions.",
        ):
            self.assertIn(token, dict_b)

        str_b = ib.build_block_b({"study_profile": "Focus on problem-first derivations."})
        self.assertIn("Focus on problem-first derivations.", str_b)

        list_b = ib.build_block_b({"study_profile": ["Rule one.", "Rule two."]})
        self.assertIn("Rule one.", list_b)
        self.assertIn("Rule two.", list_b)

    def test_9500_char_cap_and_priority_trimming(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            course_dir = self._make_course_dir(
                tmp,
                config={
                    "study_profile": {
                        "name": "Large Profile",
                        "discipline": "Engineering",
                        "pedagogy_rules": ["Check units on every equation."],
                    }
                },
            )
            (course_dir / "style-guides" / "style.md").write_text(
                ("Style paragraph for geotechnical writing.\n\n" * 260),
                encoding="utf-8",
            )
            (course_dir / "AGENTS.md").write_text(
                ("Workspace note paragraph.\n\n" * 260),
                encoding="utf-8",
            )

            bundle = ib.build_custom_instructions_bundle(course_dir)
            self.assertLessEqual(bundle["char_count"], ib.MAX_CUSTOM_INSTRUCTIONS_CHARS)
            self.assertLessEqual(len(bundle["instructions"]), 9500)
            self.assertNotIn("block_a", bundle["truncated_sections"])
            self.assertIn("Block A", bundle["instructions"])
            self.assertIn("Block B", bundle["instructions"])
            self.assertIn("agents_md", bundle["truncated_sections"])

    def test_deterministic_hash_and_summary_parity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            course_dir = self._make_course_dir(
                tmp,
                config={
                    "study_profile": {
                        "name": "Slope Stability",
                        "discipline": "Geotechnical",
                    }
                },
            )
            bundle_1 = ib.build_custom_instructions_bundle(course_dir)
            bundle_2 = ib.build_custom_instructions_bundle(course_dir)

            self.assertEqual(bundle_1["hash"], bundle_2["hash"])
            self.assertEqual(len(bundle_1["hash"]), 64)
            self.assertEqual(bundle_1["short_hash"], bundle_1["hash"][:8])
            self.assertEqual(
                bundle_1["hash"],
                hashlib.sha256(bundle_1["instructions"].encode("utf-8")).hexdigest(),
            )
            self.assertTrue(bundle_1["block_a_layer"])
            self.assertIn("Slope Stability", bundle_1["block_b_layer"])

            cfg = json.loads((course_dir / "course_config.json").read_text(encoding="utf-8"))
            mf = json.loads((course_dir / "manifest.json").read_text(encoding="utf-8"))

            summary_stale = ib.build_notebook_summary(
                cfg,
                bundle_1["hash"],
                mf,
                chat_state="Clear Stale Chat Needed",
                refreshed_at="2026-12-15T18:30:00Z",
            )
            self.assertIn("Brightspace Study Sync", summary_stale)
            self.assertIn("1. Scope source checkboxes", summary_stale)
            self.assertIn("2. Clear stale chat after syncs", summary_stale)
            self.assertIn("3. Chat vs. Studio split", summary_stale)
            self.assertIn("Primary: 2 | Secondary: 1 | Quarantined Discovery: 1", summary_stale)
            self.assertIn("Chat State: Clear Stale Chat Needed", summary_stale)
            self.assertIn("2026-12-15T18:30:00Z", summary_stale)
            self.assertIn(f"Config Hash (SHA-256): {bundle_1['short_hash']}", summary_stale)

            synced_bundle = ib.write_custom_instructions_file(course_dir, mark_synced=True)
            cfg_synced = json.loads((course_dir / "course_config.json").read_text(encoding="utf-8"))
            summary_clean = ib.build_notebook_summary(cfg_synced, synced_bundle["hash"], mf)
            self.assertIn("Chat State: Synced & Clean", summary_clean)
            self.assertIn(f"Config Hash (SHA-256): {synced_bundle['short_hash']}", summary_clean)
            self.assertRegex(
                summary_clean,
                r"Last Refresh \(UTC\): \d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",
            )

    def test_zero_em_or_en_dashes_anywhere(self) -> None:
        for rel in ("scripts/instructions_builder.py", "tests/test_instructions_builder.py"):
            content = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("\u2014", content, f"Em dash found in {rel}")
            self.assertNotIn("\u2013", content, f"En dash found in {rel}")

        with tempfile.TemporaryDirectory() as tmp:
            course_dir = self._make_course_dir(
                tmp,
                config={"study_profile": "Test\u2014em and\u2013en dash"},
            )
            (course_dir / "style-guides" / "s.md").write_text("A\u2014B\u2013C", encoding="utf-8")
            bundle = ib.build_custom_instructions_bundle(course_dir)
            self.assertNotIn("\u2014", bundle["instructions"])
            self.assertNotIn("\u2013", bundle["instructions"])
            summary = ib.build_notebook_summary(
                {"course_code": "X", "study_profile": "A\u2014B\u2013C"},
                bundle["hash"],
            )
            self.assertNotIn("\u2014", summary)
            self.assertNotIn("\u2013", summary)


if __name__ == "__main__":
    unittest.main()
