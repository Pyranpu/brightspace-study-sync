"""Wave 2 integration tests for course_sync, gemini_refine, claude_hooks, hooks.json, and .gitignore."""

from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import claude_hooks  # noqa: E402
import course_sync  # noqa: E402
import gemini_refine  # noqa: E402

# Minimal valid 1x1 transparent PNG bytes.
TINY_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def _run_cli(func, argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = func(argv)
    return code, buf.getvalue()


def _mock_ankiconnect_urlopen(recorded_requests: list[tuple[str, dict]]):
    def _fake_urlopen(req, timeout=None):  # noqa: ARG001
        payload = json.loads(req.data.decode("utf-8"))
        action = payload.get("action")
        recorded_requests.append((req.full_url, payload))
        if action == "createDeck":
            resp_obj = {"result": 1, "error": None}
        elif action == "addNotes":
            notes = payload.get("params", {}).get("notes", [])
            resp_obj = {"result": [100 + i for i in range(len(notes))], "error": None}
        elif action == "storeMediaFile":
            resp_obj = {"result": payload.get("params", {}).get("filename", "img.png"), "error": None}
        elif action == "addNote":
            resp_obj = {"result": 202, "error": None}
        else:
            resp_obj = {"result": None, "error": None}
        resp = mock.MagicMock()
        resp.read.return_value = json.dumps(resp_obj).encode("utf-8")
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = False
        return resp

    return _fake_urlopen


class Wave2IntegrationTests(unittest.TestCase):
    def test_course_sync_init_and_config_workflow_and_storage_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Default workflow_mode and storage_mode on init.
            code, _ = _run_cli(
                course_sync.main,
                ["init", "--course", "CVG5175", "--root", str(root)],
            )
            self.assertEqual(code, 0)
            cdir_default = root / "CVG5175"
            cfg_default = json.loads((cdir_default / "course_config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg_default.get("workflow_mode"), "antigravity_default")
            self.assertEqual(cfg_default.get("storage_mode"), "google_drive")

            # Explicit workflow_mode and storage_mode on init.
            code, _ = _run_cli(
                course_sync.main,
                [
                    "init",
                    "--course",
                    "CVG5180",
                    "--root",
                    str(root),
                    "--workflow-mode",
                    "gemini_offload",
                    "--storage-mode",
                    "local",
                ],
            )
            self.assertEqual(code, 0)
            cdir_custom = root / "CVG5180"
            cfg_custom = json.loads((cdir_custom / "course_config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg_custom.get("workflow_mode"), "gemini_offload")
            self.assertEqual(cfg_custom.get("storage_mode"), "local")

            # Update existing course_config.json via config subcommand.
            code, _ = _run_cli(
                course_sync.main,
                [
                    "config",
                    "--course-dir",
                    str(cdir_default),
                    "--workflow-mode",
                    "gemini_offload",
                    "--storage-mode",
                    "local",
                ],
            )
            self.assertEqual(code, 0)
            cfg_updated = json.loads((cdir_default / "course_config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg_updated.get("workflow_mode"), "gemini_offload")
            self.assertEqual(cfg_updated.get("storage_mode"), "local")

    def test_course_sync_anki_push_without_course_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cards_path = Path(tmp) / "cards.json"
            cards_path.write_text(
                json.dumps(
                    [
                        {
                            "front": "State Darcy's law.",
                            "back": "q = -k * i * A",
                            "explanation": "Laminar flow in saturated porous media.",
                            "source": "Lecture 2, Slide 4",
                            "tags": ["cvg5175"],
                        }
                    ]
                ),
                encoding="utf-8",
            )
            recorded: list[tuple[str, dict]] = []
            with mock.patch("urllib.request.urlopen", side_effect=_mock_ankiconnect_urlopen(recorded)):
                code, out = _run_cli(
                    course_sync.main,
                    [
                        "anki",
                        "push",
                        "-i",
                        str(cards_path),
                        "--deck",
                        "CVG5175",
                        "--notetype",
                        "BSS_Atomic_v1",
                        "--strictness",
                        "level_1_open",
                    ],
                )
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertEqual(data.get("deck"), "CVG5175")
            self.assertEqual(data.get("added"), 1)
            self.assertTrue(recorded)
            self.assertTrue(all(url == "http://127.0.0.1:8765" for url, _ in recorded))

    def test_course_sync_anki_occlude_without_course_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            img_path = tmp_dir / "diagram.png"
            img_path.write_bytes(TINY_PNG_BYTES)
            boxes_path = tmp_dir / "boxes.json"
            boxes_path.write_text(
                json.dumps([{"left": 10, "top": 20, "width": 30, "height": 15, "label": "Sigma 1"}]),
                encoding="utf-8",
            )
            recorded: list[tuple[str, dict]] = []
            with mock.patch("urllib.request.urlopen", side_effect=_mock_ankiconnect_urlopen(recorded)):
                code, out = _run_cli(
                    course_sync.main,
                    [
                        "anki",
                        "occlude",
                        "-i",
                        str(img_path),
                        "--boxes",
                        str(boxes_path),
                        "--deck",
                        "CVG5175",
                        "--header",
                        "Mohr Circle",
                        "--source",
                        "Lecture 3",
                        "--strictness",
                        "level_1_open",
                        "--url",
                        "http://127.0.0.1:8765",
                    ],
                )
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertEqual(data.get("deck"), "CVG5175")
            self.assertEqual(data.get("note_id"), 202)
            self.assertEqual(data.get("boxes"), 1)
            actions = [payload.get("action") for _, payload in recorded]
            self.assertIn("storeMediaFile", actions)
            self.assertIn("addNote", actions)

    def test_course_sync_toc_zip_handoff_flags_oversized_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _run_cli(course_sync.main, ["init", "--course", "CVG5175", "--root", str(root)])
            cdir = root / "CVG5175"

            zip_path = root / "toc_export.zip"
            oversized_bytes = b"A" * (10 * 1024 * 1024 + 512 * 1024)  # 10.5 MB
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("notes/small.md", "# Lecture 1\nShort summary.\n")
                zf.writestr("slides/oversized.pdf", oversized_bytes)

            code, out = _run_cli(
                course_sync.main,
                ["sync", "--course-dir", str(cdir), "--toc-zip-handoff", str(zip_path)],
            )
            self.assertEqual(code, 0)
            data = json.loads(out)
            oversized = data.get("oversized_files", [])
            self.assertTrue(
                any("oversized.pdf" in str(entry) for entry in oversized),
                f"Expected oversized.pdf in oversized_files, got: {oversized}",
            )
            self.assertFalse(
                any("small.md" in str(entry) for entry in oversized),
                f"small.md should not be flagged as oversized: {oversized}",
            )
            prompt_low = data.get("handoff_prompt", "").lower()
            self.assertIn("organize", prompt_low)
            self.assertIn("notebooklm", prompt_low)

    def test_course_sync_instructions_build_summary_and_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _run_cli(course_sync.main, ["init", "--course", "CVG5175", "--root", str(root)])
            cdir = root / "CVG5175"

            code, out = _run_cli(
                course_sync.main,
                ["instructions", "--course-dir", str(cdir), "build", "--summary"],
            )
            self.assertEqual(code, 0)
            data = json.loads(out)
            summary = data.get("notebook_summary", "")
            self.assertIsInstance(summary, str)
            self.assertTrue(len(summary) > 0)
            expected_hash = str(data.get("hash", ""))[:8]
            self.assertEqual(len(expected_hash), 8)
            self.assertEqual(data.get("summary_hash_short"), expected_hash)
            self.assertIn(f"Config Hash (SHA-256): {expected_hash}", summary)

    def test_gemini_refine_gemini_sync_writes_handoff_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wdir = Path(tmp) / "CVG5175"
            wdir.mkdir(parents=True)
            code, out = _run_cli(
                gemini_refine.main,
                ["gemini-sync", "--workspace", str(wdir), "--allow-outside-workspace", "--note", "Refine week 3 study notes"],
            )
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertIsInstance(data, dict)
            handoff_dir = wdir / ".sync_staging" / "gemini_handoff"
            self.assertTrue(handoff_dir.is_dir(), f"Expected handoff dir at {handoff_dir}")
            packets = list(handoff_dir.iterdir())
            self.assertTrue(len(packets) >= 1, "Expected at least one handoff packet file")

    def test_claude_hooks_blocks_gemini_handoff_and_detects_workspace(self) -> None:
        self.assertIn(".sync_staging/gemini_handoff", claude_hooks.NOTEBOOKLM_FORBIDDEN_PATHS)
        self.assertIn(".sync_staging/gemini_handoff", claude_hooks.FORBIDDEN_NLM_PATHS)

        with tempfile.TemporaryDirectory() as tmp:
            cdir = Path(tmp) / "CVG5175"
            cdir.mkdir(parents=True)
            (cdir / "course_config.json").write_text(
                json.dumps({"course_code": "CVG5175", "strictness_level": "level_2_research"}),
                encoding="utf-8",
            )

            for bad_path in (
                "./.sync_staging/gemini_handoff/packet.md",
                "C:\\Courses\\CVG5175\\.sync_staging\\gemini_handoff\\packet.md",
            ):
                code, out = claude_hooks.handle_pre_tool_use(
                    {
                        "cwd": str(cdir),
                        "tool_name": "mcp__plugin_nlm_notebooklm__source_add",
                        "tool_input": {"file_path": bad_path},
                    }
                )
                self.assertEqual(code, 2, f"Expected exit code 2 for {bad_path}, got {code}: {out}")

            detected = claude_hooks._detect_course_dir({"workspacePaths": [str(cdir)]})
            self.assertIsNotNone(detected)
            self.assertEqual(detected.resolve(), cdir.resolve())

    def test_hooks_json_wave2_schema(self) -> None:
        hooks_path = REPO_ROOT / "hooks" / "hooks.json"
        data = json.loads(hooks_path.read_text(encoding="utf-8"))

        self.assertIn("brightspace-study-sync", data)
        self.assertNotIn("hooks", data)
        group = data["brightspace-study-sync"]

        commands: list[str] = []
        for event_entries in group.values():
            for entry in event_entries:
                for hook in entry.get("hooks", []):
                    cmd = hook.get("command", "")
                    if cmd:
                        commands.append(cmd)

        self.assertTrue(len(commands) > 0)
        for cmd in commands:
            self.assertNotIn("${PLUGIN_ROOT}", cmd)
            self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", cmd)
            if "python" in cmd.lower():
                self.assertIn("-X utf8", cmd)

        pre_entries = group.get("PreToolUse", [])
        self.assertTrue(len(pre_entries) >= 1)
        self.assertTrue(bool(pre_entries[0].get("matcher")))
        self.assertTrue(
            any(h.get("onFailure") == "block" for e in pre_entries for h in e.get("hooks", []))
        )

        post_entries = group.get("PostToolUse", [])
        self.assertTrue(len(post_entries) >= 1)
        self.assertTrue(bool(post_entries[0].get("matcher")))

        stop_entries = group.get("Stop", [])
        stop_cmds = [h.get("command", "") for e in stop_entries for h in e.get("hooks", [])]
        self.assertTrue(any("scripts/methodology_log.py" in c for c in stop_cmds))

    def test_gitignore_lists_wave2_paths(self) -> None:
        gitignore_text = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
        lines = {line.strip() for line in gitignore_text.splitlines()}
        self.assertIn(".brightspace-sync/extensions.json", lines)
        self.assertIn(".sync_staging/", lines)

    def test_zero_em_or_en_dashes_in_wave2_files(self) -> None:
        wave2_files = [
            REPO_ROOT / "scripts" / "course_sync.py",
            REPO_ROOT / "scripts" / "gemini_refine.py",
            REPO_ROOT / "scripts" / "claude_hooks.py",
            REPO_ROOT / "hooks" / "hooks.json",
            REPO_ROOT / ".gitignore",
            Path(__file__).resolve(),
        ]
        for path in wave2_files:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"Em-dash found in {path}")
            self.assertNotIn("\u2013", text, f"En-dash found in {path}")


if __name__ == "__main__":
    unittest.main()
