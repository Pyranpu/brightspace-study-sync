#!/usr/bin/env python3
"""Tests for TOOL_MANIFEST.json, MCP default profile cap, and module re-exports."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import course_sync  # noqa: E402
import course_sync_html  # noqa: E402
import course_sync_io  # noqa: E402
import course_sync_reports  # noqa: E402
import study_panel_http  # noqa: E402
import study_panel_mcp  # noqa: E402
import study_panel_state  # noqa: E402
import study_panel_tools  # noqa: E402

MANIFEST_PATH = REPO_ROOT / "TOOL_MANIFEST.json"
EXPECTED_DEFAULT_CORE = {
    "open_study_sources",
    "app_get_state",
    "app_set_lock_mode",
    "app_toggle_source",
    "app_bulk_toggle_sources",
    "app_get_custom_instructions",
}
EXPECTED_OPTIONAL = {
    "app_anki_push",
    "app_list_extensions",
    "app_toggle_extension",
    "app_get_extension_pair_code",
}


class TestToolManifest(unittest.TestCase):
    def test_manifest_matches_tool_definitions(self) -> None:
        self.assertTrue(MANIFEST_PATH.is_file(), "TOOL_MANIFEST.json must exist at repo root")
        raw = MANIFEST_PATH.read_text(encoding="utf-8")
        self.assertNotIn("\u2014", raw)
        self.assertNotIn("\u2013", raw)
        manifest = json.loads(raw)

        self.assertIn("version", manifest)
        self.assertEqual(manifest["default_profile_cap"], 15)
        self.assertEqual(manifest["total_tools"], len(study_panel_mcp.TOOL_DEFINITIONS))
        self.assertEqual(manifest["total_tools"], 19)

        entries = manifest["tools"]
        self.assertIsInstance(entries, list)
        self.assertEqual(len(entries), len(study_panel_mcp.TOOL_DEFINITIONS))

        manifest_names = [e["name"] for e in entries]
        def_names = [t["name"] for t in study_panel_mcp.TOOL_DEFINITIONS]
        self.assertEqual(manifest_names, def_names)

        default_names = set()
        optional_names = set()
        defs_by_name = {t["name"]: t for t in study_panel_mcp.TOOL_DEFINITIONS}
        for entry in entries:
            self.assertIn(entry["read_or_write"], ("read", "write"))
            self.assertIsInstance(entry["default_profile"], bool)
            self.assertIsInstance(entry["estimated_schema_tokens"], int)
            self.assertGreater(entry["estimated_schema_tokens"], 0)
            expected_tokens = max(1, len(json.dumps(defs_by_name[entry["name"]])) // 4)
            self.assertEqual(entry["estimated_schema_tokens"], expected_tokens)
            self.assertTrue(str(entry.get("description") or "").strip())
            if entry["default_profile"]:
                default_names.add(entry["name"])
            else:
                optional_names.add(entry["name"])

        self.assertEqual(manifest["default_profile_count"], len(default_names))
        self.assertLessEqual(len(default_names), 15)
        self.assertEqual(len(default_names), 15)
        self.assertTrue(EXPECTED_DEFAULT_CORE.issubset(default_names))
        self.assertEqual(optional_names, EXPECTED_OPTIONAL)

    def test_tools_list_respects_default_and_full_profiles(self) -> None:
        with patch.dict(os.environ, {"BSS_MCP_PROFILE": "default"}, clear=False):
            default_resp = study_panel_mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertIsNotNone(default_resp)
        default_tools = default_resp["result"]["tools"]
        builtin_default = [t["name"] for t in default_tools if t["name"] in study_panel_mcp.TOOL_HANDLERS]
        self.assertLessEqual(len(builtin_default), 15)
        self.assertEqual(len(builtin_default), 15)
        self.assertTrue(EXPECTED_DEFAULT_CORE.issubset(set(builtin_default)))
        for opt in EXPECTED_OPTIONAL:
            self.assertNotIn(opt, builtin_default)

        with patch.dict(os.environ, {"BSS_MCP_PROFILE": "full"}, clear=False):
            full_resp = study_panel_mcp.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertIsNotNone(full_resp)
        full_tools = full_resp["result"]["tools"]
        builtin_full = [t["name"] for t in full_tools if t["name"] in study_panel_mcp.TOOL_HANDLERS]
        self.assertEqual(len(builtin_full), 19)
        self.assertEqual(len(study_panel_mcp.TOOL_HANDLERS), 19)
        for opt in EXPECTED_OPTIONAL:
            self.assertIn(opt, builtin_full)

    def test_course_sync_reexports(self) -> None:
        for name in (
            "utc_now_iso",
            "save_json_atomic",
            "load_course_state",
            "is_primary_local_path",
            "resolve_source_group",
            "get_profile_path",
            "load_user_profile",
            "save_user_profile",
            "validate_downloaded_file",
            "sanitize_windows_segment",
            "sanitize_windows_filename",
            "slugify",
            "compute_sha256_file",
            "compute_sha256_bytes",
            "NOTEBOOKLM_ALLOWED_EXTENSIONS",
            "NOTEBOOKLM_FORBIDDEN_PATHS",
        ):
            self.assertIs(getattr(course_sync, name), getattr(course_sync_io, name))

        for name in (
            "HTMLToMarkdownParser",
            "html_to_markdown",
            "sniff_document_title",
            "extract_pdf_outline",
            "_extract_html_from_zip",
            "_extract_docx_title",
            "_extract_pptx_title",
            "_extract_pdf_title",
        ):
            self.assertIs(getattr(course_sync, name), getattr(course_sync_html, name))

        for name in (
            "generate_course_index_and_summaries",
            "_ics_utc_stamp",
            "export_deadlines",
            "_build_sync_report",
            "_yaml_quote",
        ):
            self.assertIs(getattr(course_sync, name), getattr(course_sync_reports, name))

    def test_study_panel_mcp_reexports(self) -> None:
        for name in (
            "APP_RESOURCE_URI",
            "CSP_META",
            "PANEL_HTML_PATH",
            "RESOURCE_DEFINITION",
            "SERVER_INFO",
            "TOOL_DEFINITIONS",
            "TOOL_MANIFEST_PATH",
            "_load_plugin_version",
            "filter_tools_for_profile",
            "get_default_profile_tool_names",
            "load_tool_manifest",
        ):
            self.assertIs(getattr(study_panel_mcp, name), getattr(study_panel_tools, name))

        for name in (
            "resolve_courses_root",
            "_resolve_effective_courses_root",
            "_is_explicit_courses_root",
            "_validate_folder_name",
            "list_studio_outputs",
            "discover_courses",
            "discover_course_folders",
            "_compact_extensions_list",
            "_panel_style_payload",
        ):
            self.assertIs(getattr(study_panel_mcp, name), getattr(study_panel_state, name))

        for name in (
            "StudyPanelHTTPServer",
            "StudyPanelHTTPHandler",
            "is_loopback_host",
            "read_message",
            "write_message",
            "_inject_session_token",
            "_is_valid_loopback_host_header",
            "_is_valid_loopback_origin",
        ):
            self.assertIs(getattr(study_panel_mcp, name), getattr(study_panel_http, name))


if __name__ == "__main__":
    unittest.main()
