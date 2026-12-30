"""Tests for the bundled Anki & Flashcards extension (v0.7.3)."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
EXT_DIR = REPO_ROOT / "extensions" / "anki"
EXT_SCRIPT = EXT_DIR / "scripts" / "anki_sync.py"
SHIM_SCRIPT = REPO_ROOT / "scripts" / "anki_sync.py"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import extension_registry  # noqa: E402
import scripts.anki_sync as shim_anki  # noqa: E402


def _mock_urlopen_response(payload: object) -> mock.MagicMock:
    body = json.dumps(payload).encode("utf-8")
    resp = mock.MagicMock()
    resp.read.return_value = body
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


class _Cp1252Buffer(io.StringIO):
    encoding = "cp1252"

    def write(self, s: str) -> int:
        s.encode("cp1252")
        return super().write(s)


class AnkiExtensionManifestTests(unittest.TestCase):
    def test_manifest_valid_and_version_locked(self) -> None:
        ok, errors, manifest = extension_registry.validate_extension_manifest(EXT_DIR)
        self.assertTrue(ok, f"Manifest validation failed: {errors}")
        self.assertEqual(manifest["id"], "anki")
        expected_version = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(manifest["version"], expected_version)
        self.assertEqual(manifest["category"], "study")
        self.assertEqual(manifest["tier"], "first_party")
        self.assertTrue(manifest["default_enabled"])
        self.assertTrue(manifest["workspace_contract"]["respects_strictness"])
        self.assertTrue(manifest["workspace_contract"]["notebooklm_isolated"])
        self.assertEqual(manifest["templates"], ["templates/BSS_Atomic_v1"])

        cmd_names = [c["name"] for c in manifest["cli_commands"]]
        self.assertIn("anki-sync", cmd_names)

        tools = {t["name"]: t for t in manifest["mcp_tools"]}
        self.assertIn("ext_anki_push", tools)
        self.assertEqual(tools["ext_anki_push"]["module"], "scripts/anki_sync.py")
        self.assertEqual(tools["ext_anki_push"]["handler"], "mcp_anki_push")

        cards = manifest["panel_cards"]
        self.assertTrue(cards)
        self.assertEqual(cards[0]["slot"], "launcher")

    def test_discovery_surfaces_tool_and_card(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "extensions_state.json"
            tools = extension_registry.get_enabled_mcp_tools(
                repo_root=REPO_ROOT, user_root=Path(tmp) / "user_exts", state_file=state_file
            )
            self.assertTrue(any(t["name"] == "ext_anki_push" for t in tools))

            cards = extension_registry.get_enabled_panel_cards(
                repo_root=REPO_ROOT, user_root=Path(tmp) / "user_exts", state_file=state_file
            )
            self.assertTrue(any(c.get("extension_id") == "anki" and c.get("slot") == "launcher" for c in cards))


class AnkiTemplateAndShimTests(unittest.TestCase):
    def test_template_resolution_prefers_extension_and_falls_back(self) -> None:
        expected_ext = (EXT_DIR / "templates" / "BSS_Atomic_v1").resolve()
        self.assertEqual(shim_anki.resolve_template_dir("BSS_Atomic_v1"), expected_ext)

        # Fallback to repo root when extension-local dir does not exist
        canonical_mod = sys.modules[shim_anki.resolve_template_dir.__module__]
        with tempfile.TemporaryDirectory() as tmp_ext:
            with mock.patch.object(canonical_mod, "EXTENSION_DIR", Path(tmp_ext)):
                resolved = shim_anki.resolve_template_dir("BSS_Atomic_v1")
        self.assertEqual(resolved, (REPO_ROOT / "templates" / "BSS_Atomic_v1").resolve())

        with self.assertRaises(ValueError):
            shim_anki.resolve_template_dir("../escape")

    def test_copied_templates_match_root(self) -> None:
        root_tpl = REPO_ROOT / "templates" / "BSS_Atomic_v1"
        ext_tpl = EXT_DIR / "templates" / "BSS_Atomic_v1"
        for name in ("front.html", "back.html", "styling.css", "model.json"):
            self.assertTrue((ext_tpl / name).is_file(), f"Missing {name} in extension")
            self.assertEqual(
                (ext_tpl / name).read_text(encoding="utf-8"),
                (root_tpl / name).read_text(encoding="utf-8"),
                f"Template drift in {name}",
            )

    def test_shim_comment_and_cli_help(self) -> None:
        shim_text = SHIM_SCRIPT.read_text(encoding="utf-8")
        self.assertIn(
            "# v0.7.3 compatibility shim -> extensions/anki/scripts/anki_sync.py; planned removal in v1.0.0",
            shim_text,
        )
        for name in (
            "ANKICONNECT_URL",
            "DEFAULT_NOTETYPE",
            "export_anki_tsv",
            "lint_anki_tsv",
            "push_notes_to_anki",
            "mcp_anki_push",
            "resolve_template_dir",
            "main",
        ):
            self.assertTrue(hasattr(shim_anki, name), f"Shim missing attribute {name}")

        for script in (EXT_SCRIPT, SHIM_SCRIPT):
            proc = subprocess.run(
                [sys.executable, str(script), "--help"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("anki_sync", proc.stdout)

    def test_safe_write_handles_cp1252_output(self) -> None:
        buf = _Cp1252Buffer()
        shim_anki._safe_write(buf, "sigma' = sigma - u (\u03c3 \u2192 \u0394)\n")
        self.assertIn("sigma'", buf.getvalue())

    def test_zero_em_or_en_dashes(self) -> None:
        targets = [
            EXT_DIR / "extension.json",
            EXT_DIR / "README.md",
            EXT_SCRIPT,
            SHIM_SCRIPT,
            Path(__file__).resolve(),
            EXT_DIR / "templates" / "BSS_Atomic_v1" / "front.html",
            EXT_DIR / "templates" / "BSS_Atomic_v1" / "back.html",
            EXT_DIR / "templates" / "BSS_Atomic_v1" / "styling.css",
            EXT_DIR / "templates" / "BSS_Atomic_v1" / "model.json",
        ]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"Em dash found in {path}")
            self.assertNotIn("\u2013", text, f"En dash found in {path}")


class McpAnkiPushTests(unittest.TestCase):
    def test_missing_and_invalid_course_dir(self) -> None:
        res_missing = shim_anki.mcp_anki_push({})
        self.assertFalse(res_missing["ok"])
        self.assertEqual(res_missing["error_type"], "missing_course_dir")

        res_bad_dir = shim_anki.mcp_anki_push({"course_dir": str(REPO_ROOT / "does-not-exist-anki")})
        self.assertFalse(res_bad_dir["ok"])
        self.assertEqual(res_bad_dir["error_type"], "course_dir_not_found")

        res_bad_args = shim_anki.mcp_anki_push("not-a-dict")  # type: ignore[arg-type]
        self.assertFalse(res_bad_args["ok"])
        self.assertEqual(res_bad_args["error_type"], "invalid_args")

    def test_ankiconnect_offline_returns_hint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            course_dir = Path(tmp) / "CVG5175"
            study_sets = course_dir / "notes" / "study-sets"
            study_sets.mkdir(parents=True)
            (study_sets / "week1_flashcards.json").write_text(
                json.dumps([{"front": "Q1", "back": "A1"}]),
                encoding="utf-8",
            )
            with mock.patch(
                "urllib.request.urlopen",
                side_effect=urllib.error.URLError("Connection refused"),
            ):
                res = shim_anki.mcp_anki_push({"course_dir": str(course_dir), "deck": "CVG5175::W1"})
        self.assertFalse(res["ok"])
        self.assertEqual(res["error_type"], "ankiconnect_offline")
        self.assertIn("2055492159", res["error"])
        self.assertIn("1011095603", res["error"])

    def test_respects_excluded_assessment_and_level3_and_path_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            course_dir = Path(tmp) / "CVG5175"
            study_sets = course_dir / "notes" / "study-sets"
            study_sets.mkdir(parents=True)
            (course_dir / "course_config.json").write_text(
                json.dumps({"strictness_level": "level_3_locked"}),
                encoding="utf-8",
            )
            (course_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "items": {
                            "quiz-1": {
                                "topic_id": "quiz-1",
                                "status": "excluded_assessment",
                                "local_path": "notes/study-sets/quiz_cards.json",
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            (study_sets / "quiz_cards.json").write_text(
                json.dumps([{"front": "Quiz Q", "back": "Quiz A"}]),
                encoding="utf-8",
            )
            cards_file = study_sets / "week1_flashcards.json"
            cards_file.write_text(
                json.dumps(
                    [
                        {
                            "front": "Valid Q",
                            "back": "Valid A",
                            "explanation": "Must be stripped at L3",
                            "topic_id": "lec-1",
                        },
                        {
                            "front": "Excluded Q",
                            "back": "Excluded A",
                            "topic_id": "quiz-1",
                        },
                    ]
                ),
                encoding="utf-8",
            )

            # Traversal rejected
            bad_path = shim_anki.mcp_anki_push(
                {"course_dir": str(course_dir), "cards_path": "../../outside.json"}
            )
            self.assertFalse(bad_path["ok"])
            self.assertEqual(bad_path["error_type"], "invalid_path")

            # Non-loopback URL rejected
            bad_url = shim_anki.mcp_anki_push(
                {
                    "course_dir": str(course_dir),
                    "cards_path": str(cards_file),
                    "url": "http://example.com:8765",
                }
            )
            self.assertFalse(bad_url["ok"])
            self.assertEqual(bad_url["error_type"], "invalid_url")

            # Excluded file rejected
            bad_excl = shim_anki.mcp_anki_push(
                {"course_dir": str(course_dir), "cards_path": "notes/study-sets/quiz_cards.json"}
            )
            self.assertFalse(bad_excl["ok"])
            self.assertEqual(bad_excl["error_type"], "excluded_assessment")

            seen_payloads = []

            def fake_urlopen(req, timeout=None):
                payload = json.loads(req.data.decode("utf-8"))
                seen_payloads.append(payload)
                if payload["action"] == "createDeck":
                    return _mock_urlopen_response({"result": 1, "error": None})
                return _mock_urlopen_response({"result": [101], "error": None})

            with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                res = shim_anki.mcp_anki_push(
                    {"course_dir": str(course_dir), "cards_path": str(cards_file)}
                )

            self.assertTrue(res["ok"], res)
            self.assertEqual(res["strictness_level"], "level_3_locked")
            self.assertEqual(res["skipped_excluded"], 1)
            add_call = next(p for p in seen_payloads if p["action"] == "addNotes")
            notes = add_call["params"]["notes"]
            self.assertEqual(len(notes), 1)
            self.assertEqual(notes[0]["fields"]["Front"], "Valid Q")
            self.assertEqual(notes[0]["fields"]["Explanation"], "")


if __name__ == "__main__":
    unittest.main()
