"""Unit tests for scripts/mcp_detect.py."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import mcp_detect  # noqa: E402


def _write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class McpDetectTests(unittest.TestCase):
    def test_config_path_precedence_workspace_primary_legacy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            workspace = root / "workspace"

            legacy_cfg = _write_json(
                home / ".gemini" / "antigravity" / "mcp_config.json",
                {
                    "mcpServers": {
                        "gws-drive": {"disabled": True, "disabledTools": ["trash_file"]},
                        "gws-calendar": {"disabled": False},
                    }
                },
            )
            primary_cfg = _write_json(
                home / ".gemini" / "config" / "mcp_config.json",
                {
                    "mcpServers": {
                        "gws-drive": {"disabled": False, "disabledTools": ["create_file"]},
                        "gws-docs": {},
                    }
                },
            )
            workspace_cfg = _write_json(
                workspace / ".agents" / "mcp_config.json",
                {
                    "mcpServers": {
                        "gdrive": {"disabled": True, "disabledTools": ["delete_file"]},
                    }
                },
            )

            result = mcp_detect.detect_workspace_mcp(home_dir=home, workspace_dir=workspace)
            servers = result["servers"]

            # Workspace config wins over primary and legacy for drivemcp.
            self.assertTrue(servers["drivemcp"]["present"])
            self.assertFalse(servers["drivemcp"]["enabled"])
            self.assertTrue(servers["drivemcp"]["disabled"])
            self.assertEqual(servers["drivemcp"]["matched_name"], "gdrive")
            self.assertEqual(servers["drivemcp"]["source_file"], str(workspace_cfg))
            self.assertEqual(servers["drivemcp"]["disabled_tools"], ["delete_file"])

            # Primary config provides docsmcp.
            self.assertTrue(servers["docsmcp"]["enabled"])
            self.assertEqual(servers["docsmcp"]["matched_name"], "gws-docs")
            self.assertEqual(servers["docsmcp"]["source_file"], str(primary_cfg))

            # Legacy config fills in calendarmcp when not overridden.
            self.assertTrue(servers["calendarmcp"]["enabled"])
            self.assertEqual(servers["calendarmcp"]["matched_name"], "gws-calendar")
            self.assertEqual(servers["calendarmcp"]["source_file"], str(legacy_cfg))

            # Missing servers remain absent.
            self.assertFalse(servers["sheetsmcp"]["present"])
            self.assertFalse(servers["slidesmcp"]["present"])

    def test_detects_all_five_canonical_servers_via_gws_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_json(
                Path(tmp) / "mcp_config.json",
                {
                    "mcpServers": {
                        "gws-drive": {
                            "serverUrl": "https://drivemcp.googleapis.com/mcp/v1",
                            "disabledTools": ["create_file", "trash_file"],
                        },
                        "gws-docs": {
                            "serverUrl": "https://docsmcp.googleapis.com/mcp/v1",
                        },
                        "gws-sheets": {
                            "serverUrl": "https://sheetsmcp.googleapis.com/mcp/v1",
                        },
                        "gws-slides": {
                            "serverUrl": "https://slidesmcp.googleapis.com/mcp/v1",
                            "disabled": True,
                        },
                        "gws-calendar": {
                            "serverUrl": "https://calendarmcp.googleapis.com/mcp/v1",
                            "disabled": True,
                        },
                    }
                },
            )

            result = mcp_detect.detect_workspace_mcp(config_paths=[cfg])
            self.assertEqual(
                result["present_servers"],
                ["drivemcp", "docsmcp", "sheetsmcp", "slidesmcp", "calendarmcp"],
            )
            self.assertEqual(
                result["enabled_servers"],
                ["drivemcp", "docsmcp", "sheetsmcp"],
            )
            self.assertTrue(result["any_enabled"])
            self.assertFalse(result["all_enabled"])
            self.assertEqual(
                result["servers"]["drivemcp"]["disabled_tools"],
                ["create_file", "trash_file"],
            )
            self.assertTrue(result["servers"]["slidesmcp"]["disabled"])
            self.assertFalse(result["servers"]["slidesmcp"]["enabled"])

    def test_invalid_json_is_recorded_without_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_cfg = Path(tmp) / "bad_mcp_config.json"
            bad_cfg.write_text("{not valid json", encoding="utf-8")

            result = mcp_detect.detect_workspace_mcp(config_paths=[bad_cfg])
            self.assertFalse(result["any_enabled"])
            self.assertEqual(len(result["errors"]), 1)
            self.assertEqual(result["errors"][0]["path"], str(bad_cfg))

    def test_select_workspace_tier_all_three_tiers(self) -> None:
        empty_detection = mcp_detect.detect_workspace_mcp(config_paths=[])

        # Tier 2 fallback when nothing is enabled and no export URL is provided.
        tier2 = mcp_detect.select_workspace_tier(empty_detection)
        self.assertEqual(tier2["tier"], 2)
        self.assertEqual(tier2["name"], "manual_handoff")

        # Tier 0 when readonly_export_url is provided.
        tier0 = mcp_detect.select_workspace_tier(
            empty_detection,
            readonly_export_url="https://docs.google.com/document/d/abc/export?format=txt",
        )
        self.assertEqual(tier0["tier"], 0)
        self.assertEqual(tier0["name"], "readonly_export")
        self.assertIn("export?format=txt", tier0["readonly_export_url"])

        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_json(
                Path(tmp) / "mcp_config.json",
                {"mcpServers": {"gws-drive": {}, "gws-docs": {"disabled": True}}},
            )
            enabled_detection = mcp_detect.detect_workspace_mcp(config_paths=[cfg])

            # Tier 1 when at least one Workspace MCP server is enabled.
            tier1 = mcp_detect.select_workspace_tier(enabled_detection)
            self.assertEqual(tier1["tier"], 1)
            self.assertEqual(tier1["name"], "workspace_mcp")
            self.assertEqual(tier1["enabled_servers"], ["drivemcp"])
            self.assertEqual(tier1["disabled_servers"], ["docsmcp"])

            # prefer_manual forces Tier 2 even when MCP is enabled.
            forced_manual = mcp_detect.select_workspace_tier(
                enabled_detection,
                readonly_export_url="https://example.com/export.txt",
                prefer_manual=True,
            )
            self.assertEqual(forced_manual["tier"], 2)
            self.assertEqual(forced_manual["name"], "manual_handoff")

    def test_fetch_readonly_export_uses_urllib(self) -> None:
        class FakeResponse:
            status = 200
            headers = mock.MagicMock()

            def __init__(self) -> None:
                self.headers.get.return_value = "text/plain; charset=utf-8"
                self.headers.get_content_charset.return_value = "utf-8"

            def read(self) -> bytes:
                return b"Spec Rev 42\nHello from readonly export."

            def geturl(self) -> str:
                return "https://docs.google.com/document/d/123/export?format=txt"

            def __enter__(self) -> FakeResponse:
                return self

            def __exit__(self, exc_type, exc, tb) -> bool:
                return False

        with mock.patch("mcp_detect.urllib.request.urlopen", return_value=FakeResponse()) as m_open:
            pulled = mcp_detect.fetch_readonly_export(
                "https://docs.google.com/document/d/123/export?format=txt",
                timeout=10,
            )

        m_open.assert_called_once()
        self.assertEqual(pulled["status"], 200)
        self.assertEqual(pulled["content_type"], "text/plain; charset=utf-8")
        self.assertIn("Spec Rev 42", pulled["content"])

        with self.assertRaises(ValueError):
            mcp_detect.fetch_readonly_export("file:///etc/passwd")

    def test_cli_json_and_summary_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "ws"
            _write_json(
                workspace / ".agents" / "mcp_config.json",
                {"mcpServers": {"gws-sheets": {"disabledTools": ["clear_values"]}}},
            )

            json_out = io.StringIO()
            with mock.patch("mcp_detect.Path.home", return_value=Path(tmp) / "no_home"):
                with contextlib.redirect_stdout(json_out):
                    rc = mcp_detect.main(["--workspace", str(workspace), "--json"])
            self.assertEqual(rc, 0)
            payload = json.loads(json_out.getvalue())
            self.assertEqual(payload["tier"]["tier"], 1)
            self.assertTrue(payload["detection"]["servers"]["sheetsmcp"]["enabled"])

            text_out = io.StringIO()
            with mock.patch("mcp_detect.Path.home", return_value=Path(tmp) / "no_home"):
                with contextlib.redirect_stdout(text_out):
                    rc_text = mcp_detect.main(["--workspace", str(workspace)])
            self.assertEqual(rc_text, 0)
            self.assertIn("Tier 1", text_out.getvalue())
            self.assertIn("sheetsmcp: enabled (gws-sheets)", text_out.getvalue())


if __name__ == "__main__":
    unittest.main()
