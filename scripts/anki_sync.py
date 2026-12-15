#!/usr/bin/env python3
"""Anki TSV linter, exporter, strictness lock, and CLI for Brightspace Study Sync.

MIT-clean implementation using Python 3.10+ standard library only.
References AnkiConnect (add-on 2055492159) and Onigiri (add-on 1011095603) by ID only.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Iterable

try:
    from scripts.strictness import STRICTNESS_LEVELS, migrate_strictness_config
except ImportError:
    try:
        from strictness import STRICTNESS_LEVELS, migrate_strictness_config
    except ImportError:
        _scripts_dir = str(Path(__file__).resolve().parent)
        if _scripts_dir not in sys.path:
            sys.path.insert(0, _scripts_dir)
        from strictness import STRICTNESS_LEVELS, migrate_strictness_config

ANKICONNECT_URL = "http://127.0.0.1:8765"
ANKICONNECT_ADDON_ID = "2055492159"
ONIGIRI_ADDON_ID = "1011095603"
DEFAULT_NOTETYPE = "BSS_Atomic_v1"
TSV_COLUMNS = ("GUID", "NoteType", "Front", "Back", "Explanation", "Source", "Tags")


def _validate_strictness_level(strictness_level: str) -> str:
    """Validate strictness_level against STRICTNESS_LEVELS."""
    if strictness_level not in STRICTNESS_LEVELS:
        raise ValueError(
            f"Invalid strictness_level {strictness_level!r}. "
            f"Expected one of: {', '.join(STRICTNESS_LEVELS)}."
        )
    return strictness_level


def generate_note_guid(deck: str, notetype: str, front: str) -> str:
    """Return a deterministic 10-char SHA-256 hex ID from (deck, notetype, front)."""
    payload = f"{deck}\x1f{notetype}\x1f{front}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:10]


def sanitize_field(value: Any) -> str:
    """Convert value to a single-line, tab-free string safe for Anki TSV."""
    if value is None:
        return ""
    text = str(value)
    text = text.replace("\r\n", "<br>").replace("\r", "<br>").replace("\n", "<br>")
    text = text.replace("\t", " ")
    return text


def _normalize_tags(raw_tags: Any) -> str:
    """Normalize tags from a list/iterable or string into space-separated tokens."""
    if raw_tags is None:
        return ""
    if isinstance(raw_tags, (list, tuple, set)):
        parts = [sanitize_field(tag).strip() for tag in raw_tags]
        return " ".join(part for part in parts if part)
    return sanitize_field(raw_tags).strip()


def normalize_cards(
    cards: Iterable[dict[str, Any]],
    *,
    deck: str = "Default",
    notetype: str = DEFAULT_NOTETYPE,
    strictness_level: str = "level_1_open",
) -> list[dict[str, str]]:
    """Normalize card dicts to canonical 7-column TSV records with strictness enforcement."""
    _validate_strictness_level(strictness_level)
    normalized: list[dict[str, str]] = []

    for idx, card in enumerate(cards):
        if not isinstance(card, dict):
            raise TypeError(f"Card at index {idx} must be a dict, got {type(card).__name__}.")

        lowered = {str(k).strip().lower(): v for k, v in card.items()}
        card_notetype = sanitize_field(
            lowered.get("notetype") or lowered.get("note_type") or notetype
        ).strip()
        if not card_notetype:
            card_notetype = notetype

        front = sanitize_field(lowered.get("front", ""))
        back = sanitize_field(lowered.get("back", ""))
        if strictness_level == "level_3_locked":
            explanation = ""
        else:
            explanation = sanitize_field(lowered.get("explanation", ""))
        source = sanitize_field(lowered.get("source", ""))
        tags = _normalize_tags(lowered.get("tags"))

        raw_guid = sanitize_field(lowered.get("guid", "")).strip()
        guid = raw_guid if raw_guid else generate_note_guid(deck, card_notetype, front)

        normalized.append(
            {
                "GUID": guid,
                "NoteType": card_notetype,
                "Front": front,
                "Back": back,
                "Explanation": explanation,
                "Source": source,
                "Tags": tags,
            }
        )

    return normalized


def export_anki_tsv(
    cards: Iterable[dict[str, Any]],
    *,
    deck: str = "Default",
    notetype: str = DEFAULT_NOTETYPE,
    strictness_level: str = "level_1_open",
    output_path: str | Path | None = None,
) -> str:
    """Export normalized cards to Anki 2.1.54+ / 23.10+ TSV format."""
    rows = normalize_cards(
        cards,
        deck=deck,
        notetype=notetype,
        strictness_level=strictness_level,
    )

    lines = [
        "#separator:tab",
        "#html:true",
        "#guid column:1",
        "#notetype column:2",
        "#tags column:7",
    ]
    for row in rows:
        lines.append("\t".join(row[col] for col in TSV_COLUMNS))

    tsv_text = "\n".join(lines) + "\n"

    if output_path is not None:
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(tsv_text, encoding="utf-8", newline="\n")

    return tsv_text


def lint_anki_tsv(
    tsv_text: str,
    *,
    strictness_level: str = "level_1_open",
) -> tuple[bool, list[str]]:
    """Validate Anki TSV headers, column alignment, and Level 3 explanation lock."""
    _validate_strictness_level(strictness_level)
    errors: list[str] = []

    has_separator_tab = False
    has_guid_col = False
    has_notetype_col = False
    expected_cols = len(TSV_COLUMNS)

    for line_no, raw_line in enumerate(tsv_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue

        if raw_line.startswith("#"):
            directive = stripped.lower()
            if directive == "#separator:tab":
                has_separator_tab = True
            elif directive.startswith("#guid column:"):
                has_guid_col = True
            elif directive.startswith("#notetype column:"):
                has_notetype_col = True
            elif directive.startswith("#notetype:"):
                errors.append(
                    f"Line {line_no}: standalone '#notetype:' directive is forbidden; "
                    "use '#notetype column:2' instead."
                )
            continue

        cols = raw_line.split("\t")
        if len(cols) != expected_cols:
            errors.append(
                f"Line {line_no}: expected {expected_cols} tab-separated columns, "
                f"found {len(cols)}."
            )
            continue

        if strictness_level == "level_3_locked" and cols[4].strip() != "":
            errors.append(
                f"Line {line_no}: Explanation (column 5) must be empty under "
                "level_3_locked strictness."
            )

    if not has_separator_tab:
        errors.append("Missing required header directive '#separator:tab'.")
    if not has_guid_col:
        errors.append("Missing required header directive '#guid column:'.")
    if not has_notetype_col:
        errors.append("Missing required header directive '#notetype column:'.")

    return (len(errors) == 0, errors)


class AnkiConnectError(RuntimeError):
    """Raised when an AnkiConnect transport or API call fails."""


def format_ankiconnect_setup_hint() -> str:
    """Return setup instructions for AnkiConnect and optional Onigiri."""
    return (
        "AnkiConnect is not reachable at http://127.0.0.1:8765.\n"
        "Setup steps:\n"
        f"1. Open Anki Desktop and install AnkiConnect (add-on ID: {ANKICONNECT_ADDON_ID}).\n"
        f"2. Optional: install Onigiri (add-on ID: {ONIGIRI_ADDON_ID}) for enhanced Anki UI.\n"
        "3. Restart Anki Desktop and keep it running while syncing.\n"
        "4. Verify AnkiConnect listens on http://127.0.0.1:8765."
    )


def ankiconnect_request(
    action: str,
    params: dict[str, Any] | None = None,
    *,
    url: str = ANKICONNECT_URL,
    timeout: float = 10.0,
) -> Any:
    """Send a JSON-RPC v6 request to AnkiConnect and return the result field."""
    payload = json.dumps(
        {
            "action": action,
            "version": 6,
            "params": params or {},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_body = resp.read().decode("utf-8")
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise AnkiConnectError(
            f"AnkiConnect request '{action}' failed: {exc}\n"
            f"{format_ankiconnect_setup_hint()}"
        ) from exc

    try:
        resp_data = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise AnkiConnectError(
            f"AnkiConnect returned invalid JSON for '{action}': {exc}"
        ) from exc

    if not isinstance(resp_data, dict):
        raise AnkiConnectError(
            f"Unexpected AnkiConnect response type for '{action}': "
            f"{type(resp_data).__name__}"
        )

    if resp_data.get("error") is not None:
        raise AnkiConnectError(
            f"AnkiConnect error for '{action}': {resp_data['error']}"
        )

    return resp_data.get("result")


def push_notes_to_anki(
    cards: Iterable[dict[str, Any]],
    *,
    deck: str,
    notetype: str = DEFAULT_NOTETYPE,
    strictness_level: str = "level_1_open",
    url: str = ANKICONNECT_URL,
) -> dict[str, Any]:
    """Normalize cards and push them to Anki via AnkiConnect addNotes."""
    normalized = normalize_cards(
        cards,
        deck=deck,
        notetype=notetype,
        strictness_level=strictness_level,
    )
    ankiconnect_request("createDeck", {"deck": deck}, url=url)

    notes: list[dict[str, Any]] = []
    for card in normalized:
        raw_tags = card.get("Tags", card.get("tags", ""))
        if isinstance(raw_tags, str):
            tag_list = [t for t in raw_tags.split() if t]
        else:
            tag_list = [str(tag) for tag in (raw_tags or []) if str(tag).strip()]

        notes.append(
            {
                "deckName": deck,
                "modelName": card.get("NoteType", notetype),
                "fields": {
                    "Front": str(card.get("Front", "")),
                    "Back": str(card.get("Back", "")),
                    "Explanation": str(card.get("Explanation", "")),
                    "Source": str(card.get("Source", "")),
                },
                "options": {"allowDuplicate": False},
                "tags": tag_list,
            }
        )

    if not notes:
        return {
            "deck": deck,
            "submitted": 0,
            "note_ids": [],
            "added": 0,
        }

    result = ankiconnect_request("addNotes", {"notes": notes}, url=url) or []
    return {
        "deck": deck,
        "submitted": len(notes),
        "note_ids": result,
        "added": sum(1 for note_id in result if note_id is not None),
    }


def build_occlusion_note(
    image_filename: str,
    boxes: list[dict[str, Any]],
    *,
    deck: str,
    header: str = "",
    back_extra: str = "",
    source: str = "",
    tags: list[str] | None = None,
    strictness_level: str = "level_1_open",
) -> dict[str, Any]:
    """Build a native Anki 23.10+ Image Occlusion note payload."""
    _validate_strictness_level(strictness_level)
    if not boxes:
        raise ValueError("At least one occlusion box is required.")

    occlusion_lines: list[str] = []
    for default_idx, box in enumerate(boxes, start=1):
        raw_idx = box.get("cloze_index")
        if raw_idx is None:
            raw_idx = box.get("id")
        idx = int(raw_idx) if raw_idx is not None else default_idx
        left = box["left"]
        top = box["top"]
        width = box["width"]
        height = box["height"]
        occlusion_lines.append(
            f"{{{{c{idx}::image-occlusion:rect:"
            f"left={left}:top={top}:width={width}:height={height}:oi=1}}}}"
        )

    if strictness_level == "level_3_locked":
        resolved_back_extra = ""
    else:
        parts = [p for p in (back_extra.strip(), source.strip()) if p]
        resolved_back_extra = "<br>".join(parts)

    return {
        "deckName": deck,
        "modelName": "Image Occlusion",
        "fields": {
            "Occlusion": "<br>".join(occlusion_lines),
            "Image": f'<img src="{image_filename}">',
            "Header": header,
            "Back Extra": resolved_back_extra,
        },
        "options": {"allowDuplicate": False},
        "tags": [str(tag) for tag in (tags or [])],
    }


def push_image_occlusion(
    image_path: str | Path,
    boxes: list[dict[str, Any]],
    *,
    deck: str,
    header: str = "",
    back_extra: str = "",
    source: str = "",
    tags: list[str] | None = None,
    strictness_level: str = "level_1_open",
    url: str = ANKICONNECT_URL,
) -> dict[str, Any]:
    """Upload an image to Anki media and create an Image Occlusion note."""
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"Image file not found: {path}")

    filename = path.name
    b64_data = base64.b64encode(path.read_bytes()).decode("ascii")

    ankiconnect_request("createDeck", {"deck": deck}, url=url)
    ankiconnect_request(
        "storeMediaFile",
        {"filename": filename, "data": b64_data},
        url=url,
    )

    note = build_occlusion_note(
        filename,
        boxes,
        deck=deck,
        header=header,
        back_extra=back_extra,
        source=source,
        tags=tags,
        strictness_level=strictness_level,
    )
    note_id = ankiconnect_request("addNote", {"note": note}, url=url)
    return {
        "deck": deck,
        "filename": filename,
        "note_id": note_id,
        "boxes": len(boxes),
    }


def _resolve_strictness(strictness_arg: str | None, config_path: str | None) -> str:
    """Resolve strictness level from CLI flag or optional course_config.json."""
    if strictness_arg:
        return _validate_strictness_level(strictness_arg)
    if config_path:
        cfg_data = json.loads(Path(config_path).read_text(encoding="utf-8"))
        migrated = migrate_strictness_config(cfg_data)
        return str(migrated["strictness_level"])
    return "level_1_open"


def _load_cards_json(input_path: str | Path) -> list[dict[str, Any]]:
    """Load a list of card dicts from a JSON file."""
    raw = json.loads(Path(input_path).read_text(encoding="utf-8"))
    if isinstance(raw, dict) and isinstance(raw.get("cards"), list):
        return raw["cards"]
    if isinstance(raw, list):
        return raw
    raise ValueError("Input JSON must be a list of card objects or {'cards': [...]}.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki_sync",
        description="Anki TSV linter, exporter, and sync CLI for Brightspace Study Sync.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_export = sub.add_parser("export", help="Export JSON cards to Anki TSV.")
    p_export.add_argument("-i", "--input", required=True, help="Path to input cards JSON.")
    p_export.add_argument("-o", "--output", default=None, help="Optional output TSV path.")
    p_export.add_argument("--deck", default="Default", help="Target Anki deck name.")
    p_export.add_argument("--notetype", default=DEFAULT_NOTETYPE, help="Default note type.")
    p_export.add_argument(
        "--strictness",
        choices=STRICTNESS_LEVELS,
        default=None,
        help="Strictness level override.",
    )
    p_export.add_argument("--config", default=None, help="Optional course_config.json path.")

    p_lint = sub.add_parser("lint", help="Lint an Anki TSV file.")
    p_lint.add_argument("path", nargs="?", default=None, help="Path to TSV file.")
    p_lint.add_argument("-i", "--input", dest="input_opt", default=None, help="Path to TSV file.")
    p_lint.add_argument(
        "--strictness",
        choices=STRICTNESS_LEVELS,
        default="level_1_open",
        help="Strictness level for lint checks.",
    )

    p_push = sub.add_parser("push", help="Push notes to AnkiConnect.")
    p_push.add_argument("-i", "--input", required=True, help="Path to cards JSON.")
    p_push.add_argument("--deck", default="Default", help="Target Anki deck name.")
    p_push.add_argument("--notetype", default=DEFAULT_NOTETYPE, help="Default note type.")
    p_push.add_argument(
        "--strictness",
        choices=STRICTNESS_LEVELS,
        default="level_1_open",
        help="Strictness level.",
    )
    p_push.add_argument("--url", default=ANKICONNECT_URL, help="AnkiConnect endpoint URL.")

    p_occlude = sub.add_parser("occlude", help="Push image occlusion notes to AnkiConnect.")
    p_occlude.add_argument("-i", "--image", required=True, help="Path to image file.")
    p_occlude.add_argument("--boxes", required=True, help="JSON string or path to boxes list.")
    p_occlude.add_argument("--deck", default="Default", help="Target Anki deck name.")
    p_occlude.add_argument("--header", default="", help="Optional card header.")
    p_occlude.add_argument("--source", default="", help="Optional source citation.")
    p_occlude.add_argument(
        "--strictness",
        choices=STRICTNESS_LEVELS,
        default="level_1_open",
        help="Strictness level.",
    )
    p_occlude.add_argument("--url", default=ANKICONNECT_URL, help="AnkiConnect endpoint URL.")

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for anki_sync."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "export":
        try:
            strictness = _resolve_strictness(args.strictness, args.config)
            cards = _load_cards_json(args.input)
            tsv_text = export_anki_tsv(
                cards,
                deck=args.deck,
                notetype=args.notetype,
                strictness_level=strictness,
                output_path=args.output,
            )
            if args.output is None:
                sys.stdout.write(tsv_text)
            return 0
        except Exception as exc:
            sys.stderr.write(f"Export failed: {exc}\n")
            return 1

    if args.command == "lint":
        target = args.input_opt or args.path
        if not target:
            sys.stderr.write("Lint failed: provide a TSV file path.\n")
            return 1
        try:
            tsv_text = Path(target).read_text(encoding="utf-8")
            ok, errors = lint_anki_tsv(tsv_text, strictness_level=args.strictness)
            if not ok:
                for err in errors:
                    sys.stderr.write(f"{err}\n")
                return 1
            sys.stdout.write("OK\n")
            return 0
        except Exception as exc:
            sys.stderr.write(f"Lint failed: {exc}\n")
            return 1

    if args.command == "push":
        try:
            cards = _load_cards_json(args.input)
            result = push_notes_to_anki(
                cards,
                deck=args.deck,
                notetype=args.notetype,
                strictness_level=args.strictness,
                url=args.url,
            )
            sys.stdout.write(json.dumps(result) + "\n")
            return 0
        except Exception as exc:
            sys.stderr.write(f"Push failed: {exc}\n")
            return 1

    if args.command == "occlude":
        try:
            boxes_path = Path(args.boxes)
            boxes_raw = boxes_path.read_text(encoding="utf-8") if boxes_path.is_file() else args.boxes
            boxes = json.loads(boxes_raw)
            result = push_image_occlusion(
                args.image,
                boxes,
                deck=args.deck,
                header=args.header,
                source=args.source,
                strictness_level=args.strictness,
                url=args.url,
            )
            sys.stdout.write(json.dumps(result) + "\n")
            return 0
        except Exception as exc:
            sys.stderr.write(f"Occlude failed: {exc}\n")
            return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
