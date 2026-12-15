"""Unit tests for scripts/anki_sync.py and templates/BSS_Atomic_v1/."""

from __future__ import annotations

import base64
import inspect
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import urllib.error

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.anki_sync import (  # noqa: E402
    ANKICONNECT_ADDON_ID,
    ANKICONNECT_URL,
    DEFAULT_NOTETYPE,
    ONIGIRI_ADDON_ID,
    TSV_COLUMNS,
    AnkiConnectError,
    ankiconnect_request,
    build_occlusion_note,
    export_anki_tsv,
    format_ankiconnect_setup_hint,
    generate_note_guid,
    lint_anki_tsv,
    normalize_cards,
    push_image_occlusion,
    push_notes_to_anki,
)

TEMPLATE_DIR = REPO_ROOT / "templates" / "BSS_Atomic_v1"
SAMPLE_CARDS = [
    {
        "front": "State Darcy's law for 1D saturated flow.",
        "back": "q = -k * i * A",
        "explanation": "Valid for laminar flow in saturated porous media.",
        "source": "Lecture 2, Slide 14",
        "tags": ["cvg5175", "seepage"],
    },
    {
        "front": "Define effective stress (Terzaghi).\nInclude units.",
        "back": "sigma' = sigma - u\t(kPa)",
        "explanation": "Governs shear strength and volume change.",
        "source": "Lecture 3, Slide 5",
        "tags": ["cvg5175", "stress"],
    },
]


def _lint_has_errors(result: object) -> bool:
    if isinstance(result, dict):
        return (not result.get("ok", True)) or bool(result.get("errors"))
    if isinstance(result, tuple):
        return not bool(result[0])
    if isinstance(result, list):
        return len(result) > 0
    if isinstance(result, bool):
        return not result
    return bool(result)


def _mock_urlopen_response(payload: object) -> mock.MagicMock:
    body = json.dumps(payload).encode("utf-8")
    resp = mock.MagicMock()
    resp.read.return_value = body
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


def _call_with_supported_kwargs(func, **kwargs):
    sig = inspect.signature(func)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
        return func(**kwargs)
    filtered = {k: v for k, v in kwargs.items() if k in sig.parameters}
    return func(**filtered)


class AnkiSyncConstantsTests(unittest.TestCase):
    def test_constants_and_columns(self) -> None:
        self.assertEqual(ANKICONNECT_URL, "http://127.0.0.1:8765")
        self.assertNotIn("localhost", ANKICONNECT_URL)
        self.assertEqual(ANKICONNECT_ADDON_ID, "2055492159")
        self.assertEqual(ONIGIRI_ADDON_ID, "1011095603")
        self.assertEqual(DEFAULT_NOTETYPE, "BSS_Atomic_v1")
        self.assertEqual(len(TSV_COLUMNS), 7)


class AnkiTsvExportAndLintTests(unittest.TestCase):
    def test_tsv_header_directives(self) -> None:
        tsv = export_anki_tsv(SAMPLE_CARDS, deck="CVG5175::Week1")
        lines = tsv.splitlines()
        headers = [line for line in lines if line.startswith("#")]

        self.assertIn("#separator:tab", headers)
        self.assertIn("#html:true", headers)
        self.assertIn("#guid column:1", headers)
        self.assertIn("#notetype column:2", headers)
        self.assertIn("#tags column:7", headers)
        for h in headers:
            self.assertFalse(
                h.startswith("#notetype:"),
                f"Standalone #notetype: directive must not be emitted: {h}",
            )

    def test_equal_column_counts_and_lint_catches_errors(self) -> None:
        normalized = normalize_cards(SAMPLE_CARDS)
        self.assertEqual(len(normalized), 2)

        tsv = export_anki_tsv(SAMPLE_CARDS, deck="CVG5175::Week1")
        data_rows = [
            line for line in tsv.splitlines() if line.strip() and not line.startswith("#")
        ]
        self.assertEqual(len(data_rows), 2)
        for row in data_rows:
            self.assertEqual(len(row.split("\t")), 7)

        self.assertFalse(_lint_has_errors(lint_anki_tsv(tsv)))

        # Ragged row should be flagged
        ragged_tsv = tsv.rstrip("\n") + "\nonly_one\ttwo\tthree\n"
        self.assertTrue(_lint_has_errors(lint_anki_tsv(ragged_tsv)))

        # Standalone #notetype: should be flagged
        bad_header_tsv = "#separator:tab\n#notetype:Basic\n" + "\n".join(data_rows) + "\n"
        self.assertTrue(_lint_has_errors(lint_anki_tsv(bad_header_tsv)))

    def test_fsrs_guid_stability(self) -> None:
        g1 = generate_note_guid("CVG5175::Week1", DEFAULT_NOTETYPE, "What is porosity?")
        g2 = generate_note_guid("CVG5175::Week1", DEFAULT_NOTETYPE, "What is porosity?")
        g3 = generate_note_guid("CVG5175::Week1", DEFAULT_NOTETYPE, "What is void ratio?")

        self.assertTrue(g1)
        self.assertEqual(g1, g2)
        self.assertNotEqual(g1, g3)

        tsv_a = export_anki_tsv(SAMPLE_CARDS, deck="CVG5175::Week1")
        tsv_b = export_anki_tsv(SAMPLE_CARDS, deck="CVG5175::Week1")
        guids_a = [
            r.split("\t")[0]
            for r in tsv_a.splitlines()
            if r.strip() and not r.startswith("#")
        ]
        guids_b = [
            r.split("\t")[0]
            for r in tsv_b.splitlines()
            if r.strip() and not r.startswith("#")
        ]
        self.assertEqual(guids_a, guids_b)

    def test_strictness_level_3_locked_strips_explanation(self) -> None:
        tsv_locked = export_anki_tsv(
            SAMPLE_CARDS, deck="CVG5175::Week1", strictness_level="level_3_locked"
        )
        rows_locked = [
            r for r in tsv_locked.splitlines() if r.strip() and not r.startswith("#")
        ]
        for row in rows_locked:
            cols = row.split("\t")
            self.assertEqual(len(cols), 7)
            self.assertEqual(cols[4], "")
        self.assertFalse(
            _lint_has_errors(lint_anki_tsv(tsv_locked, strictness_level="level_3_locked"))
        )

        # Non-empty Column 5 under level_3_locked must fail lint
        tsv_open = export_anki_tsv(
            SAMPLE_CARDS, deck="CVG5175::Week1", strictness_level="level_1_open"
        )
        rows_open = [
            r for r in tsv_open.splitlines() if r.strip() and not r.startswith("#")
        ]
        self.assertTrue(all(r.split("\t")[4] != "" for r in rows_open))
        self.assertTrue(
            _lint_has_errors(lint_anki_tsv(tsv_open, strictness_level="level_3_locked"))
        )

        tsv_research = export_anki_tsv(
            SAMPLE_CARDS, deck="CVG5175::Week1", strictness_level="level_2_research"
        )
        rows_research = [
            r for r in tsv_research.splitlines() if r.strip() and not r.startswith("#")
        ]
        self.assertTrue(all(r.split("\t")[4] != "" for r in rows_research))


class AnkiConnectMockTests(unittest.TestCase):
    def test_push_notes_to_anki_payloads_and_loopback(self) -> None:
        seen_requests = []

        def fake_urlopen(req, timeout=None):
            seen_requests.append(req)
            body = json.loads(req.data.decode("utf-8"))
            action = body.get("action")
            if action == "createDeck":
                return _mock_urlopen_response({"result": 1001, "error": None})
            if action == "addNotes":
                return _mock_urlopen_response({"result": [2001, 2002], "error": None})
            return _mock_urlopen_response({"result": [], "error": None})

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = push_notes_to_anki(SAMPLE_CARDS, deck="CVG5175::Week1")

        self.assertIsNotNone(res)
        self.assertGreaterEqual(len(seen_requests), 2)
        actions = []
        for req in seen_requests:
            self.assertEqual(req.full_url, "http://127.0.0.1:8765")
            payload = json.loads(req.data.decode("utf-8"))
            actions.append(payload.get("action"))

        self.assertIn("createDeck", actions)
        self.assertIn("addNotes", actions)

    def test_ankiconnect_error_includes_setup_hints(self) -> None:
        hint = format_ankiconnect_setup_hint()
        self.assertIn("2055492159", hint)
        self.assertIn("1011095603", hint)

        with mock.patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("Connection refused"),
        ):
            with self.assertRaises(AnkiConnectError) as ctx:
                ankiconnect_request("deckNames")

        msg = str(ctx.exception)
        self.assertIn("2055492159", msg)
        self.assertIn("1011095603", msg)

    def test_image_occlusion_native_anki_23_10(self) -> None:
        rects = [{"left": 0.1, "top": 0.2, "width": 0.3, "height": 0.15}]
        note_open = build_occlusion_note(
            "phase_diagram.png",
            rects,
            deck="CVG5175::Week1",
            header="Phase Relationships",
            back_extra="Explain e vs n.",
            strictness_level="level_1_open",
        )
        self.assertEqual(note_open["modelName"], "Image Occlusion")
        occlusion_val = note_open["fields"].get("Occlusion", "")
        self.assertIn("{{c1::image-occlusion:rect:", occlusion_val)
        self.assertEqual(note_open["fields"].get("Back Extra"), "Explain e vs n.")

        note_locked = build_occlusion_note(
            "phase_diagram.png",
            rects,
            deck="CVG5175::Week1",
            header="Phase Relationships",
            back_extra="Explain e vs n.",
            strictness_level="level_3_locked",
        )
        self.assertEqual(note_locked["fields"].get("Back Extra", ""), "")

        seen_payloads = []

        def fake_urlopen(req, timeout=None):
            payload = json.loads(req.data.decode("utf-8"))
            seen_payloads.append(payload)
            action = payload.get("action")
            if action == "storeMediaFile":
                return _mock_urlopen_response({"result": "phase_diagram.png", "error": None})
            if action == "addNote":
                return _mock_urlopen_response({"result": 99001, "error": None})
            return _mock_urlopen_response({"result": 1, "error": None})

        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "phase_diagram.png"
            raw_bytes = b"\x89PNG\r\n\x1a\nfake-png-bytes"
            img_path.write_bytes(raw_bytes)

            with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
                push_image_occlusion(
                    str(img_path),
                    rects,
                    deck="CVG5175::Week1",
                    header="Phase Relationships",
                    back_extra="Explain e vs n.",
                    strictness_level="level_3_locked",
                )

        actions = [p.get("action") for p in seen_payloads]
        self.assertIn("storeMediaFile", actions)
        self.assertIn("addNote", actions)

        media_call = next(p for p in seen_payloads if p.get("action") == "storeMediaFile")
        self.assertEqual(
            media_call["params"]["data"], base64.b64encode(raw_bytes).decode("ascii")
        )

        add_call = next(p for p in seen_payloads if p.get("action") == "addNote")
        note_sent = add_call["params"]["note"]
        self.assertEqual(note_sent["modelName"], "Image Occlusion")
        self.assertIn("{{c1::image-occlusion:rect:", note_sent["fields"]["Occlusion"])
        self.assertEqual(note_sent["fields"].get("Back Extra", ""), "")


class TemplateValidationTests(unittest.TestCase):
    def test_bss_atomic_template_files_exist_and_valid(self) -> None:
        required = ["front.html", "back.html", "styling.css", "model.json"]
        for name in required:
            self.assertTrue((TEMPLATE_DIR / name).is_file(), f"Missing {name}")

        front = (TEMPLATE_DIR / "front.html").read_text(encoding="utf-8")
        back = (TEMPLATE_DIR / "back.html").read_text(encoding="utf-8")
        css = (TEMPLATE_DIR / "styling.css").read_text(encoding="utf-8")
        model = json.loads((TEMPLATE_DIR / "model.json").read_text(encoding="utf-8"))

        self.assertIn("{{Front}}", front)
        self.assertIn("{{Tags}}", front)

        self.assertIn("{{FrontSide}}", back)
        self.assertIn('<hr id="answer">', back)
        self.assertIn("{{Back}}", back)
        self.assertIn("{{#Explanation}}", back)
        self.assertIn("{{#Source}}", back)

        self.assertIn(".card", css)
        self.assertIn(".card.nightMode", css)
        self.assertIn(".night-mode", css)
        self.assertIn("background: transparent", css)

        self.assertEqual(model["fields"], ["Front", "Back", "Explanation", "Source"])
        self.assertEqual(model["onigiri_addon_id"], "1011095603")
        self.assertEqual(model["ankiconnect_addon_id"], "2055492159")

    def test_zero_em_or_en_dashes(self) -> None:
        files = [
            TEMPLATE_DIR / "front.html",
            TEMPLATE_DIR / "back.html",
            TEMPLATE_DIR / "styling.css",
            TEMPLATE_DIR / "model.json",
            Path(__file__).resolve(),
        ]
        for fpath in files:
            text = fpath.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"Em-dash found in {fpath}")
            self.assertNotIn("\u2013", text, f"En-dash found in {fpath}")


if __name__ == "__main__":
    unittest.main()
