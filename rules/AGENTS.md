# Brightspace Study Sync Rules

- **Strict Assessment Boundary:** Never scrape, download, open, or automate graded quizzes, exams, tests, surveys, or active timed assessments on Brightspace. Any `Quiz`, `Exam`, or `Survey` topic (or `/d2l/lms/quizzing/` URL) must be skipped and recorded as `excluded_assessment`.
- **Opt-In Cloud Sync Only:** Never upload course files to Google Drive or NotebookLM without explicit per-course opt-in in `course_config.json` (`sync.google_drive.enabled` or `sync.notebooklm.enabled`) and user confirmation.
- **NotebookLM Source Isolation:** Keep NotebookLM **Sources** strictly limited to primary course files (`sources/` and `pages/`). Never upload `manifest.json`, `sync_report.md`, `course_config.json`, `AGENTS.md`, `CLAUDE.md`, `style-guides/`, or `notebooklm_custom_instructions.txt` as NotebookLM Sources. Put project context, rules, and formatting guides into **Configure Chat > Custom** (`notebooklm_custom_instructions.txt`), and remind the user to clear stale NotebookLM chat history after changing Sources.
- **Source Lock Enforcement:** When a course's `course_config.json` has `source_lock_mode == "strict_notebooklm"`, answer grounded course questions through the `notebooklm` MCP (`notebook_ask`) against the locked notebook rather than guessing from model memory. If the NotebookLM MCP is unavailable or the notebook is not yet synced, tell the user instead of fabricating course citations.
- **Repository Privacy:** Never commit downloaded course files, PDFs, slides, `.docx` drafts, `.gsz` files, cookies, tokens, or `Brightspace-Courses/` workspaces into the plugin repository.

## Pre-Flight Quota Guard

- **Strict Bulk-Only Scope:** Trigger this check only for bulk generation or heavy multi-document exports run directly in Antigravity. Examples include generating large Anki flashcard decks, batch-processing many PDFs locally, or exporting large study sets locally when NotebookLM is available. Small single-file edits, short notes, quick Q&A, and routine syncing never trigger this guard.
- **Pause and Warn Before Bulk Runs:** When triggered, pause before spending weekly Antigravity budget and display this exact warning copy:

```markdown
**Quota Check: Pause Before Running Bulk Generation in Antigravity**
Running large tasks (like generating hundreds of flashcards) directly in Antigravity can burn through your weekly quota in one session.

**Recommended next step:** Sync your active sources to **NotebookLM** first (using the Notebook Sources sidebar) and queue the study output or flashcard set in NotebookLM Studio so it runs on NotebookLM's separate quota. Once ready, pull the exported output straight into Antigravity.

Reply **Sync to NotebookLM** (recommended) or **Proceed in Antigravity anyway** if you want to override this guard.
```

## Companion Integrations (`agy-fast` and `Usage Monitor`)

- **`agy-fast`:** When `agy-fast` tools (`batch_search`, `quick_outline`, `read_slices`, `apply_edits`, `run_checks`) are available, prefer them for multi-file searches, outlines, and batched edits alongside this plugin's commands. Routine file operations then stay fast and low-overhead.
- **`Usage Monitor`:** Align quota warnings and context reminders with the Antigravity sidebar **Usage Monitor** icon. Remind users to start a new chat when context fills up, or run `/compact` to stay in the same thread. This integration stays compatible with `usage-monitor` (`aux_pane` and `global` layout).
