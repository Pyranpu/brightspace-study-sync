"""Tests for scripts/extension_registry.py and course_sync.py extensions CLI."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import extension_registry as er  # noqa: E402


def _make_ext(
    base: Path,
    folder: str,
    ext_id: str,
    *,
    default_enabled: bool = True,
    version: str = "1.0.0",
    module_code: str = "def ping(args):\n    return {'ok': True, 'echo': args.get('msg', '')}\n",
    cli_script: str = "import sys\nprint('cli-ok:' + ','.join(sys.argv[1:]))\n",
) -> Path:
    ext_dir = base / folder
    (ext_dir / "scripts").mkdir(parents=True, exist_ok=True)
    (ext_dir / "scripts" / "mod.py").write_text(module_code, encoding="utf-8")
    (ext_dir / "scripts" / "cli.py").write_text(cli_script, encoding="utf-8")
    manifest = {
        "schema_version": "1.0",
        "id": ext_id,
        "name": f"Ext {ext_id}",
        "version": version,
        "description": "Test extension",
        "category": "study",
        "tier": "community",
        "default_enabled": default_enabled,
        "cli_commands": [
            {"name": "ping", "script": "scripts/cli.py", "description": "Echo args"}
        ],
        "mcp_tools": [
            {
                "name": f"ext_{ext_id.replace('-', '_')}_ping",
                "module": "scripts/mod.py",
                "handler": "ping",
                "description": "Ping handler",
                "inputSchema": {"type": "object"},
            }
        ],
        "panel_cards": [
            {
                "id": "main-card",
                "title": f"Card {ext_id}",
                "slot": "launcher",
                "actions": [{"id": "go", "label": "Go", "kind": "tool", "tool": f"ext_{ext_id.replace('-', '_')}_ping"}],
            }
        ],
    }
    (ext_dir / "extension.json").write_text(json.dumps(manifest), encoding="utf-8")
    return ext_dir


class ExtensionRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="bss_ext_"))
        self.repo_root = self.tmp / "repo"
        self.user_root = self.tmp / "user_ext"
        self.state_file = self.tmp / "state.json"
        (self.repo_root / "extensions").mkdir(parents=True)
        self.user_root.mkdir(parents=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_discovery_precedence_and_underscore_skip(self) -> None:
        _make_ext(self.repo_root / "extensions", "_ignored", "ignored-ext")
        _make_ext(self.repo_root / "extensions", "alpha", "alpha-ext", version="1.0.0")
        _make_ext(self.user_root, "alpha-override", "alpha-ext", version="2.0.0")

        exts = er.discover_extensions(
            repo_root=self.repo_root,
            user_root=self.user_root,
            state_file=self.state_file,
        )
        self.assertEqual([e["id"] for e in exts], ["alpha-ext"])
        self.assertEqual(exts[0]["version"], "2.0.0")
        self.assertEqual(exts[0]["source_tier"], "user")

    def test_path_traversal_and_url_rejected(self) -> None:
        bad_dir = self.tmp / "bad"
        bad_dir.mkdir()
        bad_manifest = {
            "schema_version": "1.0",
            "id": "evil-ext",
            "name": "Evil",
            "version": "1.0.0",
            "description": "Tries traversal",
            "category": "study",
            "tier": "community",
            "cli_commands": [{"name": "run", "script": "../escape.py", "description": "Bad"}],
            "mcp_tools": [{"name": "ext_evil", "module": "https://evil.example/m.py", "handler": "go"}],
            "skills": ["/abs/path"],
        }
        (bad_dir / "extension.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
        ok, errors, _ = er.validate_extension_manifest(bad_dir)
        self.assertFalse(ok)
        joined = "\n".join(errors)
        self.assertIn("traversal", joined)
        self.assertIn("URL", joined)
        self.assertIn("relative path", joined)

    def test_enable_disable_gates_mcp_tools_and_panel_cards(self) -> None:
        _make_ext(self.repo_root / "extensions", "beta", "beta-ext", default_enabled=False)

        self.assertEqual(
            er.get_enabled_panel_cards(repo_root=self.repo_root, user_root=self.user_root, state_file=self.state_file),
            [],
        )
        with self.assertRaises(LookupError):
            er.invoke_mcp_tool(
                "ext_beta_ext_ping",
                {"msg": "hi"},
                repo_root=self.repo_root,
                user_root=self.user_root,
                state_file=self.state_file,
            )

        er.set_extension_enabled("beta-ext", True, state_file=self.state_file)
        cards = er.get_enabled_panel_cards(repo_root=self.repo_root, user_root=self.user_root, state_file=self.state_file)
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["extension_id"], "beta-ext")

        res = er.invoke_mcp_tool(
            "ext_beta_ext_ping",
            {"msg": "hello"},
            repo_root=self.repo_root,
            user_root=self.user_root,
            state_file=self.state_file,
        )
        self.assertEqual(res, {"ok": True, "echo": "hello"})

        course_dir = self.tmp / "COURSE101"
        course_dir.mkdir()
        (course_dir / "course_config.json").write_text(json.dumps({"course_code": "COURSE101"}), encoding="utf-8")
        er.set_extension_enabled("beta-ext", False, course_dir=course_dir)
        self.assertEqual(
            er.get_enabled_panel_cards(
                repo_root=self.repo_root,
                user_root=self.user_root,
                course_dir=course_dir,
                state_file=self.state_file,
            ),
            [],
        )

    def test_template_and_claude_code_validate(self) -> None:
        ok_tpl, errs_tpl, _ = er.validate_extension_manifest(REPO_ROOT / "extensions" / "_template")
        self.assertTrue(ok_tpl, errs_tpl)
        ok_cc, errs_cc, _ = er.validate_extension_manifest(REPO_ROOT / "extensions" / "claude-code")
        self.assertTrue(ok_cc, errs_cc)

    def test_course_sync_extensions_list_cli(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "course_sync.py"), "extensions", "list", "--json"],
            capture_output=True,
            text=True,
            env={**os.environ, "BSS_EXTENSIONS_STATE": str(self.state_file)},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertIsInstance(data, list)
        self.assertTrue(any(e["id"] == "claude-code" for e in data))


if __name__ == "__main__":
    unittest.main()
