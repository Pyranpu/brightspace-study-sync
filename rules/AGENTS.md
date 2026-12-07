# Brightspace Study Sync Rules

- **Strict Assessment Boundary:** Never scrape, download, open, or automate graded quizzes, exams, tests, surveys, or active timed assessments on Brightspace. Any `Quiz`, `Exam`, or `Survey` topic (or `/d2l/lms/quizzing/` URL) must be skipped and recorded as `excluded_assessment`.
- **Opt-In Cloud Sync Only:** Never upload course files to Google Drive or NotebookLM without explicit per-course opt-in in `course_config.json` (`sync.google_drive.enabled` or `sync.notebooklm.enabled`) and user confirmation.
- **NotebookLM Source Isolation:** Keep NotebookLM **Sources** strictly limited to primary course files (`sources/` and `pages/`). Never upload `manifest.json`, `sync_report.md`, `course_config.json`, `AGENTS.md`, `CLAUDE.md`, `style-guides/`, or `notebooklm_custom_instructions.txt` as NotebookLM Sources. Put project context, rules, and formatting guides into **Configure Chat > Custom** (`notebooklm_custom_instructions.txt`), and remind the user to clear stale NotebookLM chat history after changing Sources.
- **Source Lock Enforcement:** When a course's `course_config.json` has `source_lock_mode == "strict_notebooklm"`, answer grounded course questions through the `notebooklm` MCP (`notebook_ask`) against the locked notebook rather than guessing from model memory. If the NotebookLM MCP is unavailable or the notebook is not yet synced, tell the user instead of fabricating course citations.
- **Style-First Study Rule:** Before generating any study set, note, slide, figure, Word report, or Excel sheet, check for an active Style Card (`style-guides/*.md`) or personal style plugin. If none exists yet, invite the student to drop in a past assignment, rubric, or sample report via `/build-course-style`, or confirm using `skills/build-course-style/references/default-starter-style.md` backed by the 5-area Anti-AI Reference Pack.
- **NotebookLM-First Flashcards:** Route flashcard requests to **NotebookLM** (`/notebook-studio`) by default so generation runs on NotebookLM's separate quota. Only suggest Anki (`/study-sets`) in three cases: (1) NotebookLM sync hits trouble and the user still needs flashcards, (2) the active runtime is **Claude**, or (3) the user explicitly asks for an Anki deck.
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

## Companion Integrations (`agy-fast`, `Usage Monitor`, `Ponytail`, and Optional `Notion`)

- **`agy-fast` (`https://github.com/INK-Q/agy-fast`):** Batches searches, reads, and edits so everyday Antigravity tasks run faster and use less quota. When `agy-fast` tools (`batch_search`, `quick_outline`, `read_slices`, `apply_edits`, `run_checks`) are available, prefer them for multi-file searches, outlines, and batched edits alongside this plugin's commands.
- **`Usage Monitor` (`https://github.com/yuhuan-dev/antigravity-usage-monitor`):** Shows remaining weekly quota and current chat context right in the Antigravity sidebar (`aux_pane` and `global` layout). Remind users to start a new chat when context fills up, or run `/compact` to stay in the same thread.
- **`Ponytail` (Optional External Companion):** Adds `/ponytail` and `/ponytail-review` for fast implementation and final-pass code reviews. Detect `~/.gemini/config/plugins/ponytail` before proposing `/ponytail-review`, and omit it cleanly when Ponytail is not installed.
- **Optional `Notion` (`antigravity-plugins-partners/plugin/notion`):** Hosted Notion MCP (`https://mcp.notion.com/mcp`) powers the `/notion-hub` **Master Notion Semester Hub** (Course Gallery, relational module checklists, Upcoming/Calendar/No Due Date assessment views, and native `cover`/`icon`/`full_width` styling driven by `course_sync.py notion-plan`) while NotebookLM holds active primary course readings.
