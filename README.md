# Brightspace Study Sync

Sync D2L Brightspace course content into clean, isolated local study workspaces with deterministic file organization, a built-in **Study Sources** side-pane manager, opt-in Google Drive and NotebookLM sync, and reusable course style guides.

## Overview

- **Authenticated TOC-first scraping**: Uses your signed-in browser session (pausing for SSO or 2FA when prompted) to fetch the Brightspace Content table of contents via `d2l/api/le` with automatic DOM extraction fallback, writing a complete audit ledger to `sync_report.md`.
- **Isolated per-course workspaces**: Scaffolds `~/Documents/Brightspace-Courses/<COURSE_CODE>/` so each course opens cleanly as an Antigravity Project or Claude Code workspace without cluttering the plugin repository.
- **Deterministic auto-renaming and category sorting**: Classifies course files into `00-Course-Info` through `05-Review` (plus `99-Unsorted`) with prefixed filenames such as `L03_Topic-Name.pdf` and `T05_Lab-Guide.pdf`, sniffing embedded `.docx`, `.pptx`, and `.pdf` titles while preserving `locked: true` manual overrides.
- **Built-in Study Sources side-pane tab**: Official Antigravity MCP App (`Study Sources`) running alongside Browser and `usage-monitor` with zero conflict, displaying NotebookLM source-lock status, active quota pool (`NotebookLM API Pool`, `Hybrid Pool`, or `Antigravity Local`), and per-source toggles.
- **Opt-in Google Drive and NotebookLM sync**: Incremental sync via the `gdrive` CLI and `notebooklm` MCP when enabled per course. Primary course files (`sources/`, `pages/`) stay isolated from manifests, rules, logs, and style guides.
- **Course Reference and Style Builder**: `build-course-style` generates reusable Style Cards and workflow guides from course rubrics, paired with cross-platform `scripts/diff_docx.py` for format-only `.docx` verification.
- **Strict academic integrity boundary**: Graded quizzes, exams, surveys, and active timed assessments (`/d2l/lms/quizzing/`) are never scraped or queued for querying.

## Quick Install (2 Steps)

Zero `pip` or `npm` installation is required at runtime: all Python helpers use the Python 3 standard library only, and `ui/dist/panel.html` is pre-bundled.

1. **Clone the plugin** into your Antigravity plugins directory:

   ```bash
   git clone https://github.com/Pyranpu/brightspace-study-sync.git ~/.gemini/config/plugins/brightspace-study-sync
   ```

   On Windows PowerShell:

   ```powershell
   git clone https://github.com/Pyranpu/brightspace-study-sync.git "$HOME\.gemini\config\plugins\brightspace-study-sync"
   ```

2. **Enable the plugin** in Antigravity: restart or reload Antigravity plugins and enable **Brightspace Study Sync** in Plugins Manager.

   > Windows note: install via `git clone` or a real directory copy rather than a Windows directory junction (`mklink /J`), because Antigravity's plugin scanner skips junctions.

## Quickstart Prompts

Try any of these prompts in Antigravity after installing:

- `Sync one of my Brightspace courses into a clean local study workspace`
- `Open the Study Sources panel to manage my NotebookLM source lock`
- `Build a reusable formatting Style Card and workflow guide from my course rubrics`

## Course Workspace Layout

Each synced course lives outside the plugin folder at `~/Documents/Brightspace-Courses/<COURSE_CODE>/`:

```text
<COURSE_CODE>/
|-- sources/
|   |-- 00-Course-Info/           # INFO_ prefix (syllabi, schedules)
|   |-- 01-Lectures/              # L01_ prefix (lecture slides, notes)
|   |-- 02-Tutorials-Labs/        # T01_ prefix (tutorials, lab manuals)
|   |-- 03-Assignments-Projects/  # A01_ prefix (assignments, rubrics)
|   |-- 04-Readings-References/   # R01_ prefix (readings, references)
|   |-- 05-Review/                # REV01_ prefix (past midterms, exam review)
|   `-- 99-Unsorted/              # U01_ prefix (unclassified files)
|-- pages/                        # Extracted Brightspace HTML pages & external links
|-- notes/                        # Personal study notes (excluded from NotebookLM Sources)
|-- style-guides/                 # Course Style Cards and workflow guides
|-- course_config.json            # Course metadata, lock mode, opt-in sync settings
|-- manifest.json                 # Topic inventory, SHA-256 hashes, lock/sync state
|-- sync_report.md                # Human-readable audit ledger of the latest sync
|-- AGENTS.md                     # Per-course Antigravity instructions
`-- CLAUDE.md                     # Per-course Claude Code instructions
```

## Documentation and Adapters

- [Manifest and CLI Schema](docs/MANIFEST_SCHEMA.md): Exact v1 schemas for `course_config.json`, `manifest.json`, Source Lock invariants, and `scripts/course_sync.py`.
- [Extensions Guide](docs/EXTENSIONS.md): Build flashcard exporters, practice drills, Zotero sync, or custom style packs on top of `manifest.json`.
- [Claude Code Adapter](extensions/claude-code/CLAUDE.md): Use `brightspace-study-sync` workspaces directly from Claude Code.
- [Contributing Guide](CONTRIBUTING.md): Running tests, stdlib constraints, privacy rules, and rebuilding `ui/dist/panel.html`.

## License

MIT License. See [LICENSE](LICENSE).
