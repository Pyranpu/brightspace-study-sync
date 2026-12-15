import ast
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ui_style  # noqa: E402


class TestUiStyle(unittest.TestCase):
    def test_gate1_plain_ascii_and_no_color_encode_cp1252(self) -> None:
        style = ui_style.load_style(cli_flags={"plain": True}, env={"NO_COLOR": "1"})
        banner = ui_style.render_banner("Brightspace Study Sync", "Sub-title", style)
        table = ui_style.render_table(
            [
                {"name": "NotebookLM", "status": "ready", "detail": "Connected"},
                {"name": "Google Drive", "status": "warn", "detail": "Needs folder"},
                {"name": "Zotero", "status": "error", "detail": "Auth expired"},
                {"name": "Ponytail", "status": "not_installed", "detail": "Optional"},
            ],
            style,
        )
        progress = ui_style.render_progress(3, 5, "Sync", style)
        combined = "\n".join([banner, table, progress])
        encoded = combined.encode("cp1252")
        self.assertIsInstance(encoded, bytes)
        self.assertNotIn("\x1b[", combined)

    def test_gate2_mascot_traversal_and_bounds_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg_dir = base / "cfg"
            cfg_dir.mkdir()
            outside = base / "escape.txt"
            outside.write_text("SECRET\n", encoding="utf-8")

            # Traversal & absolute external path fall back to built-in mascot
            self.assertEqual(ui_style.load_safe_mascot_file("../escape.txt", cfg_dir), ui_style.DEFAULT_MASCOT)
            self.assertEqual(ui_style.load_safe_mascot_file(str(outside), cfg_dir), ui_style.DEFAULT_MASCOT)

            # >6 lines falls back
            too_tall = cfg_dir / "tall.txt"
            too_tall.write_text("\n".join(f"line {i}" for i in range(7)), encoding="utf-8")
            self.assertEqual(ui_style.load_safe_mascot_file("tall.txt", cfg_dir), ui_style.DEFAULT_MASCOT)

            # >24 display columns falls back
            too_wide = cfg_dir / "wide.txt"
            too_wide.write_text("X" * 25, encoding="utf-8")
            self.assertEqual(ui_style.load_safe_mascot_file("wide.txt", cfg_dir), ui_style.DEFAULT_MASCOT)

            # Valid custom mascot inside cfg_dir loads cleanly
            valid = cfg_dir / "cat.txt"
            valid.write_text("(=^.^=)\n", encoding="utf-8")
            self.assertEqual(ui_style.load_safe_mascot_file("cat.txt", cfg_dir), ["(=^.^=)"])

    def test_gate3_recursive_deep_merge_preserves_siblings(self) -> None:
        base = {
            "preset": "cat_compact",
            "panel": {"accent_hex": "#1A73E8", "show_mascot_badge": True},
        }
        override = {"panel": {"accent_hex": "#2E7D32"}}
        merged = ui_style.deep_merge(base, override)
        self.assertEqual(merged["preset"], "cat_compact")
        self.assertEqual(merged["panel"]["accent_hex"], "#2E7D32")
        self.assertTrue(merged["panel"]["show_mascot_badge"])
        self.assertEqual(base["panel"]["accent_hex"], "#1A73E8")

    def test_gate4_glyph_label_parity_and_no_color_strips_ansi(self) -> None:
        for mode in ("unicode", "ascii"):
            st = ui_style.load_style(env={"BSS_GLYPH_MODE": mode})
            for key, expected_word in (
                ("ready", "Ready"),
                ("warn", "Warn"),
                ("error", "Error"),
                ("disabled", "Off"),
                ("not_installed", "Off"),
            ):
                cell = ui_style.format_status(key, st)
                self.assertIn(expected_word, cell)
                self.assertNotIn("\ufe0f", cell)

        dirty = "\x1b[31mError\x1b[0m \u2014 check \u2013 now"
        sanitized = ui_style.sanitize_output(dirty, strip_ansi=True)
        self.assertNotIn("\x1b[", sanitized)
        self.assertNotIn("\u2014", sanitized)
        self.assertNotIn("\u2013", sanitized)

    def test_gate5_banner_width_and_no_em_en_dashes(self) -> None:
        st = ui_style.load_style(cli_flags={"style": "cat_compact"})
        banner = ui_style.render_banner("A" * 100, "B" * 100, st)
        for line in banner.splitlines():
            self.assertLessEqual(ui_style.display_width(line), 78)
        self.assertNotIn("\u2014", banner)
        self.assertNotIn("\u2013", banner)

    def test_gate6_stdlib_only_imports(self) -> None:
        source = (SCRIPTS_DIR / "ui_style.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        allowed = set(sys.stdlib_module_names)
        self.assertTrue(imported.issubset(allowed), f"Non-stdlib imports: {imported - allowed}")

    def test_gate7_sort_plugins_active_then_inactive(self) -> None:
        active, inactive = ui_style.sort_plugins([
            {"name": "Zed", "status": "ready"},
            {"name": "Alpha", "status": "error"},
            {"name": "Beta", "status": "warn"},
            {"name": "DisabledTool", "status": "disabled"},
            {"name": "AnotherOff", "status": "not_installed"},
        ])
        self.assertEqual([x["name"] for x in active], ["Alpha", "Beta", "Zed"])
        self.assertEqual([x["name"] for x in inactive], ["AnotherOff", "DisabledTool"])


if __name__ == "__main__":
    unittest.main()
