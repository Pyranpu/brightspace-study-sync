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
        lines = banner.splitlines()
        self.assertEqual(lines[0], "```text")
        self.assertEqual(lines[-1], "```")
        inner = lines[1:-1]
        self.assertEqual(len(inner), 3)
        self.assertIn("/\\_/\\", inner[0])
        self.assertIn("( o.o )", inner[1])
        self.assertIn("> ^ <", inner[2])
        for line in inner:
            self.assertLessEqual(ui_style.display_width(line), 78)
        self.assertNotIn("\u2014", banner)
        self.assertNotIn("\u2013", banner)

    def test_gate8_auto_unicode_and_setup_check_markdown_structure(self) -> None:
        import contextlib
        import io
        from unittest import mock
        import course_sync

        st_auto = ui_style.load_style(env={})
        self.assertEqual(st_auto["resolved_glyph_mode"], "unicode")
        self.assertEqual(ui_style.format_status("ready", st_auto), "\U0001f7e2 Ready")
        self.assertEqual(ui_style.format_status("warn", st_auto), "\U0001f7e1 Warn")

        buf = io.StringIO()
        clean_env = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "BSS_GLYPH_MODE", "BSS_STYLE_PRESET")}
        clean_env["TERM"] = "xterm-256color"
        with mock.patch.dict(os.environ, clean_env, clear=True), contextlib.redirect_stdout(buf):
            rc = course_sync.main(["setup-check"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertTrue(out.startswith("```text\n"))
        fence_end = out.index("\n```\n") + len("\n```\n")
        after_banner = out[fence_end:]
        self.assertIn("#### Enabled", after_banner)
        self.assertIn("| Tool | Status | Details |", after_banner)
        self.assertIn("> Next:", after_banner)
        self.assertIn("Default, Compact, or Plain Mode", after_banner)
        self.assertNotIn("course_sync.py", after_banner)
        self.assertNotIn("```", after_banner)
        self.assertIn("\U0001f7e2 Ready", after_banner)

    def test_gate9_plain_preset_persists_globally_and_renders_ascii(self) -> None:
        import contextlib
        import io
        import json
        from unittest import mock
        import course_sync

        with tempfile.TemporaryDirectory() as tmp:
            clean_env = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "BSS_GLYPH_MODE", "BSS_STYLE_PRESET", "CLAUDE_PLUGIN_DATA")}
            clean_env["PLUGIN_DATA"] = tmp
            clean_env["TERM"] = "xterm-256color"
            with mock.patch.dict(os.environ, clean_env, clear=True):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    rc_set = course_sync.main(["style", "preset", "plain", "--global"])
                self.assertEqual(rc_set, 0)
                cfg_file = Path(tmp) / "style.json"
                self.assertTrue(cfg_file.is_file())
                self.assertEqual(json.loads(cfg_file.read_text(encoding="utf-8"))["preset"], "plain")

                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc_chk = course_sync.main(["setup-check"])
                self.assertEqual(rc_chk, 0)
                out = buf.getvalue()
                self.assertIn("[OK] Ready", out)
                self.assertIn("[!] Warn", out)
                self.assertNotIn("/\\_/\\", out)
                self.assertNotIn("\U0001f7e2", out)
                self.assertIsInstance(out.encode("cp1252"), bytes)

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

    def test_setup_check_local_bridge_probe_neutral_when_absent_and_ready_when_live(self) -> None:
        import contextlib
        import io
        import json
        from unittest import mock
        import course_sync

        buf_off = io.StringIO()
        with mock.patch("course_sync.probe_local_bridge", return_value={"available": False, "port": 9494, "token_present": False}):
            with contextlib.redirect_stdout(buf_off):
                rc = course_sync.main(["--json", "setup-check"])
        self.assertEqual(rc, 0)
        items_off = json.loads(buf_off.getvalue())["items"]
        row_off = next(item for item in items_off if item["name"] == "Local Bridge (FxckMcp)")
        self.assertEqual(row_off["status"], "not_installed")
        self.assertIn("FXCKMCP_BRIDGE.md", row_off["detail"])

        buf_on = io.StringIO()
        with mock.patch("course_sync.probe_local_bridge", return_value={"available": True, "port": 9494, "token_present": True}):
            with contextlib.redirect_stdout(buf_on):
                rc = course_sync.main(["--json", "setup-check"])
        self.assertEqual(rc, 0)
        items_on = json.loads(buf_on.getvalue())["items"]
        row_on = next(item for item in items_on if item["name"] == "Local Bridge (FxckMcp)")
        self.assertEqual(row_on["status"], "ready")
        self.assertIn("127.0.0.1:9494", row_on["detail"])

    def test_setup_check_reads_default_notebooklm_and_lock_mode(self) -> None:
        import contextlib
        import io
        import json
        from unittest import mock
        import course_sync

        buf = io.StringIO()
        fake_profile = {"default_notebooklm_enabled": True, "default_lock_mode": "strict_notebooklm"}
        with mock.patch("course_sync.load_user_profile", return_value=fake_profile):
            with mock.patch("course_sync.probe_local_bridge", return_value={"available": False, "port": 9494, "token_present": False}):
                with contextlib.redirect_stdout(buf):
                    rc = course_sync.main(["--json", "setup-check"])
        self.assertEqual(rc, 0)
        items = json.loads(buf.getvalue())["items"]
        row = next(item for item in items if item["name"] == "NotebookLM Default")
        self.assertEqual(row["status"], "ready")
        self.assertIn("strict_notebooklm", row["detail"])

    def test_gemini_refine_clipboard_uses_utf8_encoding(self) -> None:
        from unittest import mock
        import gemini_refine

        fake_proc = mock.MagicMock(returncode=0)
        with mock.patch("gemini_refine.subprocess.run", return_value=fake_proc) as m_run:
            ok = gemini_refine.try_copy_to_clipboard("Stress \u03c3 <= 100 kPa")
        self.assertTrue(ok)
        self.assertEqual(m_run.call_args.kwargs.get("encoding"), "utf-8")


if __name__ == "__main__":
    unittest.main()
