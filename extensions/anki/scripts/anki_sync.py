#!/usr/bin/env python3
"""Anki TSV linter, exporter, strictness lock, MCP handler, and CLI for Brightspace Study Sync.

MIT-clean implementation using Python 3.10+ standard library only.
References AnkiConnect (add-on 2055492159) and Onigiri (add-on 1011095603) by ID only.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import ipaddress
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterable, TextIO

EXTENSION_DIR = Path(__file__).resolve().parent.parent


def _find_repo_root() -> Path:
    """Locate the BSS repository root containing plugin.json and scripts/."""
    here = Path(__file__).resolve().parent
    for candidate in (here, *here.parents):
        if (candidate / "plugin.json").is_file() and (candidate / "scripts").is_dir():
            return candidate
    if len(here.parents) >= 3:
        return here.parents[2]
    return here.parent


def _ensure_core_imports() -> None:
    """Add repo scripts/ to sys.path so strictness imports work directly or via shim."""
    repo_root = _find_repo_root()
    scripts_dir = repo_root / "scripts"
    for entry in (scripts_dir, repo_root):
        entry_str = str(entry)
        if entry.is_dir() and entry_str not in sys.path:
            sys.path.insert(0, entry_str)


try:
    from scripts.strictness import STRICTNESS_LEVELS, migrate_strictness_config
except ImportError:
    try:
        from strictness import STRICTNESS_LEVELS, migrate_strictness_config
    except ImportError:
        _ensure_core_imports()
        from strictness import STRICTNESS_LEVELS, migrate_strictness_config

ANKICONNECT_URL = "http://127.0.0.1:8765"
ANKICONNECT_ADDON_ID = "2055492159"
ONIGIRI_ADDON_ID = "1011095603"
DEFAULT_NOTETYPE = "BSS_Atomic_v1"
TSV_COLUMNS = ("GUID", "NoteType", "Front", "Back", "Explanation", "Source", "Tags")


def resolve_template_dir(notetype: str = DEFAULT_NOTETYPE) -> Path:
    """Resolve note type template directory, preferring extensions/anki/templates/ first."""
    name = str(notetype or "").strip()
    if (
        not name
        or name in {".", ".."}
        or any(sep in name for sep in ("/", "\\", ":", "\x00"))
        or ".." in Path(name).parts
    ):
        raise ValueError(f"Invalid template name: {notetype!r}")

    ext_templates = (EXTENSION_DIR / "templates").resolve()
    ext_candidate = (ext_templates / name).resolve()
    if not ext_candidate.is_relative_to(ext_templates):
        raise ValueError(f"Template name escapes extension templates directory: {notetype!r}")
    if ext_candidate.is_dir():
        return ext_candidate

    repo_templates = (_find_repo_root() / "templates").resolve()
    repo_candidate = (repo_templates / name).resolve()
    if repo_candidate.is_relative_to(repo_templates) and repo_candidate.is_dir():
        return repo_candidate

    return ext_candidate


DEFAULT_TEMPLATE_DIR = resolve_template_dir(DEFAULT_NOTETYPE)


def _safe_write(stream: TextIO, text: str) -> None:
    """Write text to a stream without crashing on Windows cp1252 console encodings."""
    try:
        stream.write(text)
    except UnicodeEncodeError:
        encoding = getattr(stream, "encoding", None) or "ascii"
        safe_text = text.encode(encoding, errors="replace").decode(encoding, errors="replace")
        stream.write(safe_text)


def _is_loopback_url(url: str) -> bool:
    """Return True only when URL uses http/https and targets a loopback host."""
    try:
        parsed = urllib.parse.urlparse(str(url or "").strip())
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").strip().lower().strip("[]")
    if not host:
        return False
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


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
    if not _is_loopback_url(url):
        raise ValueError(f"Refusing non-loopback AnkiConnect URL: {url!r}")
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
    except UnicodeDecodeError as exc:
        raise AnkiConnectError(
            f"AnkiConnect returned non-UTF-8 response for '{action}': {exc}"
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

    safe_filename = html.escape(str(image_filename), quote=True)
    return {
        "deckName": deck,
        "modelName": "Image Occlusion",
        "fields": {
            "Occlusion": "<br>".join(occlusion_lines),
            "Image": f'<img src="{safe_filename}">',
            "Header": header,
            "Back Extra": resolved_back_extra,
        },
        "options": {"allowDuplicate": False},
        "tags": [str(tag) for tag in (tags or [])],
    }


MAX_IMAGE_OCCLUSION_BYTES = 10 * 1024 * 1024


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
    size_bytes = path.stat().st_size
    if size_bytes > MAX_IMAGE_OCCLUSION_BYTES:
        raise ValueError(
            f"Image file '{path.name}' exceeds 10 MB limit ({size_bytes} bytes)."
        )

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


def _collect_excluded_assessments(course_dir: Path) -> tuple[set[str], set[str]]:
    """Return (excluded_topic_ids, excluded_local_paths) from manifest.json."""
    manifest_path = course_dir / "manifest.json"
    if not manifest_path.is_file():
        return set(), set()
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set(), set()
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, dict):
        return set(), set()

    excluded_ids: set[str] = set()
    excluded_paths: set[str] = set()
    for tid, item in items.items():
        if not isinstance(item, dict):
            continue
        if item.get("status") != "excluded_assessment":
            continue
        key_id = str(item.get("topic_id") or tid).strip()
        if key_id:
            excluded_ids.add(key_id)
        local_rel = str(item.get("local_path") or "").strip().replace("\\", "/").lstrip("./")
        if local_rel:
            excluded_paths.add(local_rel)
    return excluded_ids, excluded_paths


def _filter_excluded_cards(
    cards: list[dict[str, Any]],
    excluded_ids: set[str],
    excluded_paths: set[str],
) -> tuple[list[dict[str, Any]], int]:
    """Drop cards explicitly linked to excluded_assessment items."""
    kept: list[dict[str, Any]] = []
    skipped = 0
    for card in cards:
        if not isinstance(card, dict):
            kept.append(card)
            continue
        lowered = {str(k).strip().lower(): v for k, v in card.items()}
        if lowered.get("status") == "excluded_assessment" or lowered.get("excluded_assessment") is True:
            skipped += 1
            continue
        card_tid = str(lowered.get("topic_id") or "").strip()
        if card_tid and card_tid in excluded_ids:
            skipped += 1
            continue
        raw_src = str(lowered.get("source_path") or "").strip().replace("\\", "/").lstrip("./")
        if raw_src and raw_src in excluded_paths:
            skipped += 1
            continue
        kept.append(card)
    return kept, skipped


def _resolve_cards_path(course_dir: Path, cards_raw: str) -> Path:
    """Locate cards JSON safely, matching app_anki_push lookup rules."""
    if cards_raw:
        candidate_raw = Path(cards_raw).expanduser()
        if not candidate_raw.is_absolute():
            if ".." in candidate_raw.parts:
                raise ValueError("cards_path must not contain '..' traversal segments.")
            resolved = (course_dir / candidate_raw).resolve()
            if not resolved.is_relative_to(course_dir):
                raise ValueError("Relative cards_path escapes course directory.")
            return resolved
        return candidate_raw.resolve()

    study_sets_dir = (course_dir / "notes" / "study-sets").resolve()
    if not study_sets_dir.is_dir():
        raise FileNotFoundError("No flashcard JSON found under notes/study-sets/.")
    candidates = sorted(study_sets_dir.glob("*flashcard*.json")) + sorted(
        study_sets_dir.glob("*anki*.json")
    )
    if not candidates:
        candidates = sorted(study_sets_dir.glob("*.json"))
    for cand in candidates:
        resolved = cand.resolve()
        if resolved.is_relative_to(study_sets_dir) and resolved.is_file():
            return resolved
    raise FileNotFoundError("No flashcard JSON found under notes/study-sets/.")


def mcp_anki_push(args: dict[str, Any]) -> dict[str, Any]:
    """MCP tool handler matching the app_anki_push contract without subprocess overhead."""
    if not isinstance(args, dict):
        return {
            "ok": False,
            "error_type": "invalid_args",
            "error": "Tool arguments must be a dict.",
        }

    course_dir_raw = str(args.get("course_dir") or "").strip()
    if not course_dir_raw:
        return {
            "ok": False,
            "error_type": "missing_course_dir",
            "error": "course_dir is required.",
        }

    course_dir = Path(course_dir_raw).expanduser().resolve()
    if not course_dir.is_dir():
        return {
            "ok": False,
            "error_type": "course_dir_not_found",
            "error": f"Course directory not found: {course_dir}",
        }

    cards_raw = str(args.get("cards_path") or "").strip()
    try:
        cards_path = _resolve_cards_path(course_dir, cards_raw)
    except (ValueError, FileNotFoundError) as exc:
        return {
            "ok": False,
            "error_type": "cards_not_found" if isinstance(exc, FileNotFoundError) else "invalid_path",
            "error": str(exc),
        }

    if not cards_path.is_file():
        return {
            "ok": False,
            "error_type": "cards_not_found",
            "error": f"Cards JSON file not found: {cards_path}",
        }
    if cards_path.suffix.lower() != ".json":
        return {
            "ok": False,
            "error_type": "invalid_path",
            "error": f"Expected a .json cards file, got: {cards_path.name}",
        }

    excluded_ids, excluded_paths = _collect_excluded_assessments(course_dir)
    if cards_path.is_relative_to(course_dir):
        cards_rel = cards_path.relative_to(course_dir).as_posix()
        if cards_rel in excluded_paths:
            return {
                "ok": False,
                "error_type": "excluded_assessment",
                "error": f"Refusing to push excluded_assessment file: {cards_rel}",
            }

    url = str(args.get("url") or ANKICONNECT_URL).strip() or ANKICONNECT_URL
    if not _is_loopback_url(url):
        return {
            "ok": False,
            "error_type": "invalid_url",
            "error": f"Refusing non-loopback AnkiConnect URL: {url!r}",
        }

    deck = str(args.get("deck") or course_dir.name or "Default").strip() or "Default"
    notetype = str(args.get("notetype") or DEFAULT_NOTETYPE).strip() or DEFAULT_NOTETYPE
    config_path = course_dir / "course_config.json"
    strictness_arg = str(args.get("strictness") or "").strip() or None

    try:
        strictness = _resolve_strictness(
            strictness_arg,
            str(config_path) if config_path.is_file() else None,
        )
        raw_cards = _load_cards_json(cards_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {
            "ok": False,
            "error_type": "invalid_input",
            "error": str(exc),
        }

    filtered_cards, skipped_excluded = _filter_excluded_cards(
        raw_cards, excluded_ids, excluded_paths
    )
    if not filtered_cards and skipped_excluded > 0:
        return {
            "ok": False,
            "error_type": "excluded_assessment",
            "error": "All cards were skipped because they reference excluded_assessment items.",
            "skipped_excluded": skipped_excluded,
        }

    try:
        result = push_notes_to_anki(
            filtered_cards,
            deck=deck,
            notetype=notetype,
            strictness_level=strictness,
            url=url,
        )
    except AnkiConnectError as exc:
        return {
            "ok": False,
            "error_type": "ankiconnect_offline",
            "error": str(exc),
            "deck": deck,
            "cards_path": str(cards_path),
            "strictness_level": strictness,
        }
    except (ValueError, TypeError) as exc:
        return {
            "ok": False,
            "error_type": "invalid_cards",
            "error": str(exc),
        }

    return {
        "ok": True,
        "deck": deck,
        "cards_path": str(cards_path),
        "strictness_level": strictness,
        "skipped_excluded": skipped_excluded,
        "result": result,
    }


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
                _safe_write(sys.stdout, tsv_text)
            return 0
        except Exception as exc:
            _safe_write(sys.stderr, f"Export failed: {exc}\n")
            return 1

    if args.command == "lint":
        target = args.input_opt or args.path
        if not target:
            _safe_write(sys.stderr, "Lint failed: provide a TSV file path.\n")
            return 1
        try:
            tsv_text = Path(target).read_text(encoding="utf-8")
            ok, errors = lint_anki_tsv(tsv_text, strictness_level=args.strictness)
            if not ok:
                for err in errors:
                    _safe_write(sys.stderr, f"{err}\n")
                return 1
            _safe_write(sys.stdout, "OK\n")
            return 0
        except Exception as exc:
            _safe_write(sys.stderr, f"Lint failed: {exc}\n")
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
            _safe_write(sys.stdout, json.dumps(result) + "\n")
            return 0
        except Exception as exc:
            _safe_write(sys.stderr, f"Push failed: {exc}\n")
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
            _safe_write(sys.stdout, json.dumps(result) + "\n")
            return 0
        except Exception as exc:
            _safe_write(sys.stderr, f"Occlude failed: {exc}\n")
            return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
