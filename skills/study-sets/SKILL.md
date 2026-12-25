---
name: study-sets
description: Generate practice drills, Socratic concept walkthroughs, concise cheat sheets, and Anki fallback flashcards grounded strictly in synced primary course sources and module summaries.
argument_hint: "<topic or module>"
allowed_tools: Bash, Read, Write
---

# Study Sets

Use this skill right after `brightspace-sync` (or anytime on an existing course workspace) to turn course slides, readings, and extracted HTML pages into interactive study sets saved inside `<course_dir>/notes/study-sets/`.

## Guardrails

- **Optional Style Customization (Never Blocks Quick Study):** If the student already has a custom Style Card (`<course_dir>/style-guides/*.md` or personal style plugin), apply it automatically. If not, proceed immediately with `skills/build-course-style/references/default-starter-style.md` (backed by the 5-area Anti-AI Reference Pack) and simply mention `/build-course-style` as an optional later upgrade if they want outputs tailored to a past report or rubric.
- **NotebookLM-First Flashcards (3-Case Anki Rule):** Route flashcards to **NotebookLM** (`/notebook-studio`) by default so generation runs on NotebookLM's separate quota. Only suggest or generate **Anki** flashcards here in three cases: (1) the user hits trouble syncing NotebookLM and still wants flashcards, (2) the active session is running on **Claude**, or (3) the user explicitly asks for an Anki deck.
- **Source-Lock & 3-Level Strictness Respect:** Check `<course_dir>/course_config.json` (`strictness_level` / `source_lock_mode`). Under `level_2_research` or `level_3_locked`, enforce rubric full-text quotas before generating deliverables and print the verbatim Hard-Stop Brick Banner if required primary/secondary PDFs are missing. When `level_3_locked` (`strict_notebooklm`) with an active `notebook_url`, route conceptual explanations through `notebook_ask` and flashcards/quizzes/mind maps through `/notebook-studio` unless NotebookLM quota hits `>= 80%`.
- **No Graded Assessments:** Never generate materials from `excluded_assessment` topics or ask the browser to scrape active quizzes.
- **Keep Study Sets Out of NotebookLM Sources:** Save generated study sets under `<course_dir>/notes/study-sets/` (never inside `sources/` or `pages/`).
- **Respect Personal Profile:** Read `~/.brightspace-study-sync/profile.json` if present to match the student's preferred `study_style` (`exam_cram`, `deep_conceptual`, `flashcards`, or `balanced`).
- **Starter Style Formatting:** Follow `skills/build-course-style/references/default-starter-style.md` unless the course defines custom local style files. Apply all relevant rules (Text/Prose, Figures, Excel, Slides, Typography, Flashcards, and Hard Anti-AI Bans) to every deliverable.

## Pre-Flight Quota Guard

Run this check before generating bulk Anki flashcard decks or multi-document study sets directly in Antigravity. Small single-topic notes or cards bypass this check, and an explicit `"Proceed in Antigravity anyway"` reply overrides it.

When triggered, pause before running local bulk generation and display this exact warning copy:

```markdown
**Quota Check: Pause Before Running Bulk Generation in Antigravity**
Running large tasks (like generating hundreds of flashcards) directly in Antigravity can burn through your weekly quota in one session.

**Recommended next step:** Sync your active sources to **NotebookLM** first (using the Notebook Sources sidebar) and queue the study output or flashcard set in NotebookLM Studio so it runs on NotebookLM's separate quota. Once ready, pull the exported output straight into Antigravity.

Reply **Sync to NotebookLM** (recommended) or **Proceed in Antigravity anyway** if you want to override this guard.
```

## Step 1: Load Fast Recall Context

Read `<course_dir>/COURSE_INDEX.md` and the relevant `<course_dir>/notes/summaries/<module>.md` files first so you do not reload raw PDFs unnecessarily. Also read `<course_dir>/DEADLINES.md` if planning exam or assignment prep.

## Step 2: Confirm Focus and Format

If the user did not specify what to build, ask concisely (or suggest defaults from their profile):
1. **Scope:** Whole course, specific module(s), or upcoming deadline/exam.
2. **Format:**
   - **Practice Drill (`.md`):** Multi-step problems and concept-check questions with collapsible/separate worked solutions anchored to primary sources.
   - **Socratic Walkthrough (Interactive):** Step-by-step guided explanation checking understanding one concept at a time.
   - **One-Page Cheat Sheet (`.md`):** High-density equations, definitions, assumptions, and failure traps per module.
   - **Anki Flashcards (`.csv` + `.md`, fallback or explicit request):** Two-column `Front,Back` CSV ready for Anki import plus readable Markdown cards, citing exact local filenames/pages.

## Step 3: Write Output and Refresh Panel

Write deliverables to `<course_dir>/notes/study-sets/<slug>.md` (and `.csv` for Anki exports). Cite exact source filenames from `sources/` or `pages/` on every key answer or card, and remind the student they can verify or toggle sources anytime in the **Study Sources** side-pane tab.

## Step 4: Cheatsheet Whitespace & Packing QA

When generating a printable `.docx` or `.pdf` cheat sheet, run `scripts/check_docx_visual_qa.py --input <cheatsheet.docx|pdf> --columns 2 --max-trailing-gap 15` to measure per-page whitespace, trailing gaps, and two-column fill balance. If any page emits a `WARN` for trailing gaps or lopsided columns, tighten spacing or reflow blocks before finalizing.

## What to do next

Tell the student clearly where to open their finished files (`<course_dir>/notes/study-sets/<slug>.md` or `.csv` / `.docx` / `.pdf`) and offer these copy-ready commands to paste as the first line of a new chat message:
- **Save quota with NotebookLM flashcards/quizzes:** Paste `/notebook-studio flashcards` or `/notebook-studio quiz`.
- **Build an interactive calculation spreadsheet:** Paste `/interactive-excel-walkthrough`.
- **Match a past report or rubric style (optional):** Paste `/build-course-style`.
- **Explore all plugin features:** Paste `/features`.
