# Claude Code Adapter for Brightspace Study Sync

Run **Brightspace Study Sync** directly inside **Claude Code** as a native Claude Code plugin (`.claude-plugin/plugin.json`) or via the standalone installer (`--target claude` / `--target both`), sharing the exact same Python 3 stdlib CLI, 3-gate screening, `local_only` grounding, study-set generation, subagents, and `.docx` diff verification as Antigravity.

## 1. Install on a Fresh Machine

Pick one install method:

### Option A: Native Claude Code Plugin (Recommended)

Inside an active `claude` session:

```text
/plugin marketplace add Pyranpu/brightspace-study-sync
/plugin install brightspace-study-sync@pyranpu-brightspace-study-sync
```

Or load a local clone directly:

```bash
claude --plugin-dir /path/to/brightspace-study-sync
```

### Option B: Standalone Installer (`~/.claude/`)

Installs the scripts into `~/.claude/brightspace-study-sync` and copies global slash commands and subagents into `~/.claude/commands/` and `~/.claude/agents/` with resolved cross-platform paths (use `both` instead of `claude` to install for Antigravity and Claude Code together):

**Windows (PowerShell):**

```powershell
$env:BRIGHTSPACE_INSTALL_TARGET = "claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux:**

```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target claude
```

## 2. First-Run Workflow (Fresh Machine)

1. Start `claude` in `~/Documents/Brightspace-Courses` (or any working directory).
2. Run `/course-init` to scaffold `<COURSE_CODE>/` (along with `CLAUDE.md`, `.claude/commands/*.md`, and `.claude/agents/*.md`).
3. Move into the new course workspace, place your downloaded Brightspace files and `toc.json` in `.sync_staging/`, and run `/course-ingest`:

```bash
cd ~/Documents/Brightspace-Courses/<COURSE_CODE>
claude
```

## 3. Supported in Claude Code vs. Antigravity-Only

- **Supported in Claude Code:** Python 3 stdlib scripts (`course_sync.py`, `diff_docx.py`, `gemini_refine.py`), `CLAUDE.md`, `.claude/commands/` (`/course-init`, `/course-ingest`, `/course-qa`, `/study-sets`, `/style-diff`, `/drive-split`, `/gemini-refine`), `.claude/agents/` (`brightspace-sync-worker`, `brightspace-study-prep`), local 3-gate `ingest`, `local_only` Q&A, local Gemini handoff packaging (`--claude-fallback`), Anki CSV / study-set generation (`notes/study-sets/`), single-folder Google Drive `drive-upload` (if `gdrive` CLI is configured), and `.docx` formatting diffing.
- **Antigravity-only:** The **Study Sources** interactive side panel (`study_panel_mcp.py`, `ui/dist/panel.html` / `ui://` MCP App host), Antigravity's built-in `browser` subagent for automatic Brightspace scraping and live Gemini web round-trips, and Antigravity's plugin-managed `notebooklm` / `gdrive` accounts and 3-pool quota router. In Claude Code, `/gemini-refine` packages the exact handoff packet locally (saving to `.brightspace-sync/gemini_refinements/` and copying to clipboard when available) for manual paste into Gemini web.

## 4. Capability Parity Matrix

| Capability | Antigravity | Claude Code | Notes |
| :--- | :--- | :--- | :--- |
| Workspace Init (`/course-init`, `course_sync.py init`) | Yes | Yes | Works on fresh machine before any course folder exists |
| 3-Gate Screening (`screen-toc`, `ingest`, `report`, `bundle-nlm`) | Yes | Yes | Identical `course_sync.py` CLI (auto-extracts `.html.zip` to Markdown) |
| Fast-Recall Digests (`COURSE_INDEX.md`, `notes/summaries/`, `DEADLINES.md`, `course.ics`) | Yes | Yes | Read in `/course-qa` |
| Single-Folder Google Drive Sync (`drive-upload`, `--max 0` resume, 403/429 backoff) | Yes | Yes (with `gdrive` CLI) | Upload or drag-and-drop `<COURSE_CODE>/` into NotebookLM web |
| Reusable Subagents (`brightspace-sync-worker`, `brightspace-study-prep`) | Yes (`agents/`) | Yes (`.claude/agents/`) | Bundled in plugin and scaffolded by `course_sync.py init` |
| Study Sets (Anki CSV, drills, cheat sheets under `notes/study-sets/`) | Yes (or via NotebookLM Studio) | Yes (`local_only`) | Grounded directly in `sources/` and `pages/` |
| Format-Only `.docx` Diff (`diff_docx.py`) | Yes | Yes | Exact paragraph diff and HTML report |
| Gemini Prompt-Refinement Bridge (`/gemini-refine`) | Yes (Browser Bridge + Sidebar) | Local Fallback (`--claude-fallback`) | Packages packet locally in Claude Code for manual Gemini web paste |
| Study Sources Side Panel (`ui://`) + `browser` subagent + plugin `notebooklm` / `gdrive` | Yes | No | Antigravity-only host UI, browser automation, and managed accounts |

## 5. Available Slash Commands

- `/course-init`: Initialize a new `<COURSE_CODE>/` workspace from inside Claude Code.
- `/course-ingest`: Run Screen 1 (`screen-toc`), `ingest`, `export-deadlines`, and `report`.
- `/course-qa`: Answer course questions strictly from `COURSE_INDEX.md`, `notes/summaries/`, `sources/`, and `pages/` (`local_only` mode).
- `/study-sets`: Build Anki CSV flashcards, practice drills, and cheat sheets under `notes/study-sets/`.
- `/style-diff`: Audit `.docx` formatting edits with `scripts/diff_docx.py` so teammate wording stays untouched.
- `/drive-split`: Inspect `sync-plan --target google_drive` and run `drive-upload` into your single `<COURSE_CODE>` Drive folder.
- `/gemini-refine`: Package rough feedback + output context locally (`gemini_refine.py package --claude-fallback --copy`) for manual paste into Gemini web.
