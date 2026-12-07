# Claude Code Adapter for Brightspace Study Sync

Use this guide to run and test **Brightspace Study Sync** inside **Claude Code** on any `~/Documents/Brightspace-Courses/<COURSE_CODE>/` workspace.

Claude Code shares the exact same Python 3 stdlib CLI, 3-gate screening, single-folder Google Drive sync (`drive-upload`), `.html.zip` unpacking, study-set generation, subagent templates, and `.docx` diff verification as Antigravity, while staying honestly within Claude Code's native local capabilities (no NotebookLM or Gemini quota pools exist here).

## 1. Capability Parity Matrix

| Capability | Antigravity | Claude Code | Notes |
| :--- | :--- | :--- | :--- |
| 3-Gate Screening (`screen-toc`, `ingest`, `report`, `bundle-nlm`) | Yes | Yes | Identical `course_sync.py` CLI (auto-extracts `.html.zip` to Markdown) |
| Fast-Recall Digests (`COURSE_INDEX.md`, `notes/summaries/`, `DEADLINES.md`, `course.ics`) | Yes | Yes | Read in `.claude/commands/course-qa.md` |
| Single-Folder Google Drive Sync (`drive-upload`, `--max 0` resume, 403/429 backoff) | Yes | Yes (via `gdrive` CLI / `drive-upload`) | Upload or drag-and-drop `<COURSE_CODE>/` into NotebookLM web |
| Reusable Subagents (`brightspace-sync-worker`, `brightspace-study-prep`) | Yes (`agents/`) | Yes (`.claude/agents/`) | Auto-scaffolded by `course_sync.py init` |
| Study Sets (Anki CSV, drills, cheat sheets under `notes/study-sets/`) | Yes (or via NotebookLM Studio) | Yes (`local_only`) | Grounded directly in `sources/` & `pages/` |
| Format-Only `.docx` Diff (`diff_docx.py`) | Yes | Yes | Exact paragraph diff & HTML report |
| Study Sources Interactive Side Panel + `notebooklm` MCP + 3-Pool Quota Router | Yes | No | Antigravity-only MCP App & NotebookLM/Gemini pools |

## 2. Quickstart, Subagents & Scaffolded Slash Commands

`course_sync.py init` automatically writes a Claude-native `CLAUDE.md`, copies 2 worker subagents into `<course_dir>/.claude/agents/` (`brightspace-sync-worker`, `brightspace-study-prep`), and copies 5 ready-to-use commands into `<course_dir>/.claude/commands/`:

- `/course-ingest`: Run Screen 1 (`screen-toc`), `ingest`, `export-deadlines`, and `report`.
- `/course-qa`: Answer course questions strictly from `COURSE_INDEX.md`, `notes/summaries/`, `sources/`, and `pages/` (`local_only` mode).
- `/study-sets`: Build Anki CSV flashcards, practice drills, and cheat sheets under `notes/study-sets/`.
- `/style-diff`: Audit `.docx` formatting edits with `scripts/diff_docx.py` so teammate wording stays untouched.
- `/drive-split`: Inspect `sync-plan --target google_drive` and run `drive-upload` into your single `<COURSE_CODE>` Drive folder.

```bash
cd ~/Documents/Brightspace-Courses/<COURSE_CODE>
claude
```
