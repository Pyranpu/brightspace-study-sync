# Claude Code Adapter for Brightspace Study Sync

Use this guide to run and test **Brightspace Study Sync** inside **Claude Code** on any `~/Documents/Brightspace-Courses/<COURSE_CODE>/` workspace.

Claude Code shares the exact same Python 3 stdlib CLI, 3-gate screening, Drive 2-bucket split, study-set generation, and `.docx` diff verification as Antigravity, while staying honestly within Claude Code's native local capabilities (no NotebookLM or Gemini quota pools exist here).

## 1. Capability Parity Matrix

| Capability | Antigravity | Claude Code | Notes |
| :--- | :--- | :--- | :--- |
| 3-Gate Screening (`screen-toc`, `ingest`, `report`, `bundle-nlm`) | Yes | Yes | Identical `course_sync.py` CLI |
| Fast-Recall Digests (`COURSE_INDEX.md`, `notes/summaries/`, `DEADLINES.md`, `course.ics`) | Yes | Yes | Read in `.claude/commands/course-qa.md` |
| Google Drive 2-Bucket Split (`NotebookLM-Sources/` vs `Extra-Not-In-Notebook/`) | Yes | Yes (via `gdrive` CLI / `sync-plan`) | Upload or drag-and-drop `NotebookLM-Sources/` into NotebookLM web |
| Study Sets (Anki CSV, drills, cheat sheets under `notes/study-sets/`) | Yes (or via NotebookLM Studio) | Yes (`local_only`) | Grounded directly in `sources/` & `pages/` |
| Format-Only `.docx` Diff (`diff_docx.py`) | Yes | Yes | Exact paragraph diff & HTML report |
| Study Sources Interactive Side Panel + `notebooklm` MCP + 3-Pool Quota Router | Yes | No | Antigravity-only MCP App & NotebookLM/Gemini pools |

## 2. Quickstart & Scaffolded Slash Commands

`course_sync.py init` automatically writes a Claude-native `CLAUDE.md` and copies 5 ready-to-use commands into `<course_dir>/.claude/commands/`:

- `/course-ingest`: Run Screen 1 (`screen-toc`), `ingest`, `export-deadlines`, and `report`.
- `/course-qa`: Answer course questions strictly from `COURSE_INDEX.md`, `notes/summaries/`, `sources/`, and `pages/` (`local_only` mode).
- `/study-sets`: Build Anki CSV flashcards, practice drills, and cheat sheets under `notes/study-sets/`.
- `/style-diff`: Audit `.docx` formatting edits with `scripts/diff_docx.py` so teammate wording stays untouched.
- `/drive-split`: Inspect `sync-plan --target google_drive` (`NotebookLM-Sources` flat bucket vs `Extra-Not-In-Notebook`) and sync via `gdrive` CLI.

```bash
cd ~/Documents/Brightspace-Courses/<COURSE_CODE>
claude
```
