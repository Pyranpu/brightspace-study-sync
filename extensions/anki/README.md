# Anki & Flashcards Extension (v0.7.3)

First-party Brightspace Study Sync extension for exporting, linting, and pushing strictness-aware flashcards and native Anki 23.10+ Image Occlusion notes using Python 3.10+ standard library modules only.

## Layout

- `extension.json`: Declarative v1.0 extension manifest (`id: "anki"`, `version: "0.7.3"`).
- `scripts/anki_sync.py`: Canonical TSV linter/exporter, AnkiConnect client, `mcp_anki_push` handler, and CLI.
- `templates/BSS_Atomic_v1/`: MIT-clean note type assets (`front.html`, `back.html`, `styling.css`, `model.json`).
- `tests/test_anki_extension.py`: Extension manifest, template resolution, shim parity, and MCP error-handling tests.

## Compatibility Note

During v0.7.3:
- `scripts/anki_sync.py` at the repository root is retained as a thin compatibility shim delegating to `extensions/anki/scripts/anki_sync.py` (planned removal in v1.0.0).
- `templates/BSS_Atomic_v1/` at the repository root is retained for legacy docs and tests; `resolve_template_dir()` prefers `extensions/anki/templates/BSS_Atomic_v1/` first and falls back to the root directory only if absent.

## AnkiConnect & Onigiri Setup

This extension communicates strictly over loopback (`http://127.0.0.1:8765`) and never bundles third-party add-on code.

1. Open Desktop Anki and install **AnkiConnect** (add-on ID: `2055492159`).
2. Optional: install **Onigiri** (add-on ID: `1011095603`) for enhanced deck UI.
3. Restart Anki Desktop and leave it running during `push` or `occlude` operations.
4. Keep generated decks and cards under `notes/anki/` or `notes/study-sets/` so they never pollute NotebookLM Sources.

## CLI Usage

Run through the extension registry or directly via Python:

```powershell
python scripts/extension_registry.py run anki anki-sync -- export -i cards.json -o deck.tsv --deck "COURSE::Week1"
python scripts/extension_registry.py run anki anki-sync -- lint deck.tsv --strictness level_3_locked
python scripts/extension_registry.py run anki anki-sync -- push -i cards.json --deck "COURSE::Week1"
python scripts/extension_registry.py run anki anki-sync -- occlude -i diagram.png --boxes boxes.json --deck "COURSE::Week1"
```

## MCP Tool

- Tool name: `ext_anki_push`
- Handler: `scripts/anki_sync.py::mcp_anki_push`
- Arguments: `course_dir` (required), optional `cards_path`, `deck`, `notetype`, `strictness`, `url` (loopback only).
- Workspace contract: respects `course_config.json` strictness (`level_3_locked` strips `Explanation`), skips cards referencing `excluded_assessment` manifest items, refuses relative path traversal outside `course_dir`, and keeps all outputs isolated from NotebookLM Sources.

## Template: `BSS_Atomic_v1`

- Fields: `Front`, `Back`, `Explanation`, `Source`.
- Uses `background: transparent` and `.card.nightMode` / `.night-mode` selectors so cards adapt to Desktop Anki dark mode and Onigiri themes.
- Emits Anki 2.1.54+ / 23.10+ TSV headers (`#separator:tab`, `#html:true`, `#guid column:1`, `#notetype column:2`, `#tags column:7`) with deterministic 10-char SHA-256 note GUIDs for FSRS stability.
