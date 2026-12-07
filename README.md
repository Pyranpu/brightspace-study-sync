<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

**Turn any Brightspace course link and Google Drive folder into a clean, source-locked AI study workspace in minutes.**

[![Latest Release](https://img.shields.io/badge/Release-v0.5.4-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![Changelog](https://img.shields.io/badge/Release_Notes-CHANGELOG-2563eb?style=for-the-badge)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=for-the-badge)](LICENSE)
[![Python Stdlib](https://img.shields.io/badge/Runtime-Python_3_Stdlib_Only-0f172a?style=for-the-badge)](scripts/course_sync.py)

**[Download Latest Release (v0.5.4)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Release Notes](CHANGELOG.md)** | **[Extension Contract](docs/EXTENSIONS.md)** | **[Claude Code Adapter](extensions/claude-code/CLAUDE.md)**

</div>

---

Professors scatter slides, PDFs, HTML pages, and embedded handouts with names like `lec3_v2_FINAL(1).pdf`. **Brightspace Study Sync** installs as a zero-dependency Antigravity plugin (and works with Claude Code), connects **Google Drive**, **Gemini**, and **NotebookLM** in one workflow, runs **Mandatory 3-Gate Screening** across your Brightspace course, auto-renames and sorts everything, and opens a live **Study Sources** side-pane tab right alongside Browser and `usage-monitor`.

---

## Why This Uses 3 Google Tools

If you are on a Google plan (when you are not on Claude), you get **three separate usage limits** across Gemini, NotebookLM, and Antigravity. Splitting your work across all three keeps you from hitting a wall mid-week:

1. **Gemini (Think and Plan):** Run `/gemini-refine` (or click **Refine in Gemini** in **Study Sources**) to package your latest Antigravity output and rough comments locally, refine them on Gemini web using your Google plan, and approve the returned bare-trigger prompt before running it.
2. **NotebookLM (Read and Study):** Keep your readings, slides, and PDFs synced here so heavy reading, study guides, and flashcard generation run on NotebookLM's separate quota.
3. **Antigravity (Build and Edit Files):** Save your Antigravity quota for actual file work, syncing sources, formatting notes, and exporting finished materials.

---

## Recommended Companion Plugins

Install these companion plugins alongside **Brightspace Study Sync** for the smoothest setup:

- **[`agy-fast`](https://github.com/INK-Q/agy-fast):** Speeds up everyday file searches, reads, and edits directly inside Antigravity.
- **[Usage Monitor](https://github.com/yuhuan-dev/antigravity-usage-monitor):** Tracks your remaining weekly quota and current chat context right in the Antigravity sidebar. Click the **Usage Monitor** icon in the sidebar anytime to check both. When context starts filling up, open a **new chat**, or run `/compact` to keep talking in the same thread without wasting quota.
- **Ponytail (Optional Companion Plugin):** Adds `/ponytail` and `/ponytail-review` for fast implementation and final-pass code reviews. Study Sources enables the `/ponytail-review` pill when Ponytail is installed and disables it with an install hint when absent.
- **[Notion Plugin](https://developers.notion.com/guides/mcp/overview) (Optional):** Install `antigravity-plugins-partners/plugin/notion` from the Antigravity Marketplace if you want `/notion-hub` to build one Master Notion Semester Hub across all your courses.
- **Built-in `/grill-me` (No Install Needed):** `/grill-me` is a built-in Antigravity slash command (not a separate plugin) that interviews you to resolve plan or design decisions before execution.

---

## Study Sources Panel Toggles

- **Refine in Gemini:**
  - **Workspace Scope Badge & Quick Refine:** Shows whether you are inside a **Course Folder**, the **Main Plugin Project**, or **Quick Refine (No Folder Context)**. Outside a course folder, you can still paste a snippet and rough comments for a fast prompt without being blocked.
  - **Thread mode (`Reuse Gemini thread` / `New chat`):** Continues your existing Gemini web conversation or starts a fresh one.
  - **Trigger pills (`/plan`, `/ponytail-review`, `/grill-me`, `@match-my-writing-style`):** Toggles which bare Antigravity triggers Gemini should include in the returned prompt so Antigravity links them automatically (`/ponytail-review` turns off cleanly if Ponytail is not installed).
- **Queue Studio:**
  - **Output Format:** Selects the NotebookLM Studio artifact to generate (such as `Briefing Report / Study Guide`, flashcards, quiz, or mind map).
  - **Language & Focus Topic (optional):** Sets the output language and narrows generation to specific lectures, modules, or exam topics.

---

## 10-Second Install (Zero `pip` or `npm` Required)

Everything runs on the Python 3 standard library (`ui/dist/panel.html` is pre-bundled). Pick your OS:

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux:**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
```

<details>
<summary>Manual install via git clone (all platforms)</summary>

```bash
git clone https://github.com/Pyranpu/brightspace-study-sync.git ~/.gemini/config/plugins/brightspace-study-sync
```

```powershell
git clone https://github.com/Pyranpu/brightspace-study-sync.git "$HOME\.gemini\config\plugins\brightspace-study-sync"
```

> **Windows note:** Install via `git clone` or directory copy (`install.ps1`), never a Windows directory junction (`mklink /J`), because Antigravity's plugin scanner skips junctions.

</details>

### Claude Code Install & Compatibility

Claude Code users can install the repo as a native Claude Code plugin or via the standalone installer (`--target claude` or `--target both`):

**Option A (Native Claude Code Plugin):**
```text
/plugin marketplace add Pyranpu/brightspace-study-sync
/plugin install brightspace-study-sync@pyranpu-brightspace-study-sync
```

**Option B (Standalone Installer, Windows PowerShell):**
```powershell
$env:BRIGHTSPACE_INSTALL_TARGET = "claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**Option B (Standalone Installer, macOS / Linux):**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target claude
```

Start `claude` on a fresh machine, run `/course-init` to scaffold `<COURSE_CODE>/`, `cd` into it, place downloaded Brightspace files and `toc.json` in `.sync_staging/`, and run `/course-ingest`.

- **Supported in Claude Code:** Python 3 stdlib scripts (`course_sync.py`, `diff_docx.py`, `gemini_refine.py`), `CLAUDE.md`, `.claude/commands/` (`/course-init`, `/course-ingest`, `/course-qa`, `/study-sets`, `/style-diff`, `/drive-split`, `/gemini-refine`), `.claude/agents/` (`brightspace-sync-worker`, `brightspace-study-prep`), local 3-gate `ingest`, `local_only` Q&A, local Gemini handoff packaging (`--claude-fallback`), Anki/study-set generation, and `.docx` diffing.
- **Antigravity-only:** The **Study Sources** side panel (`study_panel_mcp.py`, `ui/dist/panel.html` / `ui://` MCP App host), Antigravity's built-in `browser` subagent for automatic Brightspace scraping and live Gemini web round-trips, and Antigravity's plugin-managed `notebooklm` / `gdrive` integrations (in Claude Code, `/gemini-refine` packages your prompt locally for manual paste into Gemini web). See [extensions/claude-code/CLAUDE.md](extensions/claude-code/CLAUDE.md) for full details.

> **Workspace Scope (Two-Project Model):** Brightspace Study Sync is built around dedicated per-course folders inside `Brightspace-Courses` (open one `<COURSE_CODE>/` sub-project per class so Study Sources and course files stay isolated). Plugin-wide edits or changes beyond one course belong in the main `Brightspace Link to Antigravity` plugin workspace, not inside a course folder.

### First-Time Antigravity Setup

The installer creates a starter folder at `~/Documents/Brightspace-Courses` (Windows: `Documents\Brightspace-Courses`) automatically. Continue setup directly inside Antigravity in two steps:

1. **Step 1 (Initial Plugin Setup Project):** Open that `Brightspace-Courses` folder in Antigravity (`File -> Open Folder`), enable **Brightspace Study Sync** in Plugins Manager, open a **new chat**, and paste `/setup`. `/setup` connects NotebookLM first, sets up your root **Google Drive** study folder (for example, `Brightspace Study Hub`) as your default library across all courses, and configures your preferences.
2. **Step 2 (Separate Local Folder per Course Project):** Brightspace Study Sync uses a two-layer layout so courses never mix together:
   - **Google Drive (default library across all courses):** One root Drive hub stores your synced course libraries so heavy local file copies stay optional.
   - **One Antigravity project folder per course:** Each synced course gets its own small local folder (`<COURSE_CODE>/`) opened as its own Antigravity project (`File -> Open Folder`). Keeping each course in its own project folder keeps the **Study Sources** side pane, `manifest.json`, `course_config.json`, and `AGENTS.md` isolated to that course.

---

## Check Your Setup Anytime with `/setup`

Running `/setup` gives you a guided, stateful check at any time:

1. **Silently checks what is connected:** Detects NotebookLM sign-in, your root Google Drive study folder, `agy-fast`, Usage Monitor, optional Ponytail, optional Notion access, and any saved Style Card.
2. **Walks through missing pieces one step at a time:** Connects NotebookLM first, makes dedicating your root **Google Drive** study folder the top storage step across all courses, and keeps local `courses_root` setup as the lightweight secondary step for per-course project folders.
3. **Keeps local files lightweight:** Store your primary library in Google Drive by default, and open each course's small `<COURSE_CODE>/` folder as its own Antigravity project when studying or editing files locally.

---

## Built-In Research Foundation

Every summary, study guide, flashcard, and report follows strict source grounding:

- **Primary Sources Only:** Every claim, number, and citation stays tied directly to your active primary sources.
- **Explicit Gap Flagging:** Missing, truncated, or paywalled readings are flagged clearly so you know what to fetch, and are never guessed.

---

## Master Notion Semester Hub (`/notion-hub`), NotebookLM-First Flashcards & Style-First Rule

### Master Notion Semester Hub vs. NotebookLM
- **One Master Semester Hub (`antigravity-plugins-partners/plugin/notion`):** Run `/notion-hub` (or choose it during `/brightspace-sync`) to roll every synced course into one at-a-glance Notion dashboard powered by `course_sync.py notion-plan`:
  - **At-a-glance first screen:** Compact Quick Links rail (`Brightspace`, `Google Drive`, `NotebookLM`), a **Courses Gallery** with direct links, and an **Assessments & Deadlines** tracker with four views (`Upcoming`, `Calendar`, `No Due Date` so undated self-paced quizzes stay visible, and `Completed`).
  - **Per-course filtered pages:** Clicking any course card opens that course's page with filtered inline views of its own modules and deadlines.
  - **Native Notion MCP styling (zero API tokens or browser clicking):** Applies full-width layout, covers, icons, relational databases, and views directly via Notion MCP, and persists synced IDs (`mark-synced --target notion`) so weekly re-syncs never create duplicates.
  - **Theme presets & free starters:** Pick the built-in **Swamp / Frog Pond** (`swamp_frog`) or **Clean Minimal** (`clean_minimal`) preset, or clone a free Notion Marketplace starter (`clone_template`) such as *Simple Semester Dashboard* (Christine), *School Dashboard Forest Theme* (Taylor), or *Cottagecore Study Planner* (TranquilTemplates).
- **NotebookLM:** Dedicated strictly to active primary study sources (`sources/` and `pages/`) so citations remain clean and tied to your course readings. Notion hubs and deadline trackers never enter NotebookLM Sources.

### NotebookLM-First Flashcards
- **Default (`/notebook-studio`):** Flashcards and study guides run on NotebookLM's separate compute quota by default so you preserve your weekly Antigravity budget.
- **Lightweight Backup (`/study-sets`):** Anki CSV exports and local practice drills stay ready whenever NotebookLM sync hits trouble, when you are on Claude, or when you explicitly ask for an Anki deck.

### Style-First Prerequisite (`/build-course-style`)
Run `/build-course-style` before generating deliverables. Drop in a past lab report, assignment rubric, or sample paper so future notes, slides, figures, Word docs, and Excel sheets match your own voice and layout from the start.

### Anti-AI Reference Pack
Course deliverables follow practical human standards across five areas:

| Area | Reference Standards |
| :--- | :--- |
| **Text / Prose** | [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) & [Digital.gov Plain Language Guidelines](https://digital.gov/guides/plain-language) |
| **Figures / Charts** | [Fundamentals of Data Visualization](https://clauswilke.com/dataviz/) & [Data Visualization: A Practical Introduction](https://socviz.co/) |
| **Excel / Spreadsheets** | [FAST Standard](https://fast-standard.org/) & [ICAEW 20 Principles for Good Spreadsheet Practice](https://www.icaew.com/technical/technology/excel-community/20-principles-for-good-spreadsheet-practice-2024-edition) |
| **Slides** | [Assertion-Evidence Approach](https://www.assertion-evidence.com/) & [Presentation Zen Tips](https://www.garrreynolds.com/preso-tips) |
| **Text Formatting / Typography** | [Butterick's Practical Typography](https://practicaltypography.com/) |

---

## Key Features

| Feature | What It Solves for Students |
| :--- | :--- |
| **Mandatory 3-Gate Screening** | **Screen 1 (`screen-toc`)** excludes quizzes/exams/surveys before downloading, skips cached weeks, and bookmarks multi-GB raw videos (`.mp4`/`.mov`) instead of filling your disk. **Screen 2** checks PDF/Office magic bytes and blocks expired SSO HTML login redirects disguised as PDFs. **Screen 3** audits sorting, lock hygiene, and generates instant recall summaries. |
| **Deterministic Auto-Renaming** | Turns `lec3_v2_FINAL(1).pdf` into `L03_Topic-Name.pdf` inside `00-Course-Info` through `05-Review`, using Brightspace module titles plus embedded `.docx`/`.pptx`/`.pdf` title sniffing while preserving `locked: true` manual renames across weekly re-syncs. |
| **Study Sources Side-Pane Tab** | Official Antigravity MCP App (`aux_pane` + `global`) compatible with `usage-monitor` (zero Electron CDP injection, zero port or DOM conflict). Shows live Lock Status (`LOCKED · NotebookLM Primary Sources` vs `UNLOCKED`), active quota pool (`NotebookLM API Pool` vs `Antigravity Local`), `3/3 Screens OK` status, and per-source toggles. |
| **Fast-Recall Summaries & Master Notion Hub** | Auto-writes `COURSE_INDEX.md`, per-module digests in `notes/summaries/`, `DEADLINES.md` (including TOC-only `[Assessment]` dates), and `course.ics`, and syncs every course into one relational Master Notion Semester Hub via `/notion-hub` with zero duplicate rows on re-sync. |
| **Resilient Single-Folder Drive Sync & NotebookLM** | Uploads course sources into one `<COURSE_CODE>` Drive folder via `course_sync.py drive-upload` (with `--max 0` duplicate resume, `403`/`429` rate-limit backoff, automatic `.html.zip` Markdown extraction, and `--batch-json` manifest updates), keeps rules in `notebooklm_custom_instructions.txt`, and supports two-way `to_remove` + RPC `delete_chat_history`. |
| **Gemini Prompt-Refinement Bridge (`/gemini-refine`)** | Packages your latest Antigravity output and rough feedback locally with Python stdlib (`scripts/gemini_refine.py`), sends it to Gemini web through your existing browser session (zero paid API key), preserves bare `/commands` and `@mentions`, and pauses at a preview-and-approval gate before executing. |
| **Studio Generate & 3-Pool Quota Router** | Collapsible Study Sources drawer triggers all 9 NotebookLM Studio outputs (Flashcards, Quiz, Mind Map, Audio, Video + 6 styles, Slides, Report, Infographic, Data Table) on NotebookLM's separate quota pool, displays cached `5h`/`Wk` usage, and coaches students to spread tasks across Antigravity, NotebookLM, and Gemini Web. |
| **Dedicated Sync & Study Subagents + Claude Parity** | Ships `brightspace-sync-worker` and `brightspace-study-prep` subagents for both Antigravity (`agents/`) and Claude Code (`.claude/agents/`), plus `/study-sets` Anki CSV backup and `.claude/commands/` (`/course-ingest`, `/course-qa`, `/study-sets`, `/style-diff`, `/drive-split`). |

---

## Everyday Workflow (How to Save Your Quota)

1. Run `/gemini-refine` (or open **Refine in Gemini** in **Study Sources**) with your rough comments so Gemini web builds a clean, bare-trigger prompt on its own quota, then click **Approve & Run** (or reply to run it).
2. Let **Antigravity** update local files, refresh your Notebook, or pull in a Studio export using that approved prompt.
3. For flashcards and study guides, run `/notebook-studio` first on **NotebookLM** so heavy generation uses NotebookLM's separate quota. Keep `/study-sets` ready as your Anki CSV backup if NotebookLM sync fails, if you are on Claude, or if you want an Anki file directly.

---

## Course Workspace Layout

Your primary library lives in your root Google Drive study folder across all courses, while each synced course gets a small local folder (`~/Documents/Brightspace-Courses/<COURSE_CODE>/`) opened as its own Antigravity project so **Study Sources** and course metadata stay isolated:

```text
<COURSE_CODE>/
|-- COURSE_INDEX.md               # Master syllabus, module, and file lookup map
|-- DEADLINES.md                  # Parsed course due dates
|-- course.ics                    # Importable calendar deadlines
|-- sync_report.md                # Full 3-gate screening & topic verification summary
|-- course_config.json            # Course metadata, lock mode, opt-in sync settings
|-- manifest.json                 # Topic inventory, SHA-256 hashes, lock/sync state
|-- AGENTS.md / CLAUDE.md         # Per-course AI rules & grounding guardrails
|-- sources/
|   |-- 00-Course-Info/           # INFO_ prefix (syllabi, schedules)
|   |-- 01-Lectures/              # L01_ prefix (lecture slides, notes)
|   |-- 02-Tutorials-Labs/        # T01_ prefix (tutorials, lab manuals)
|   |-- 03-Assignments-Projects/  # A01_ prefix (assignments, rubrics)
|   |-- 04-Readings-References/   # R01_ prefix (readings, references)
|   |-- 05-Review/                # REV01_ prefix (past midterms, exam review)
|   `-- 99-Unsorted/              # U01_ prefix (items awaiting manual sort)
|-- pages/                        # Extracted Brightspace HTML pages & link stubs
|-- notes/
|   |-- summaries/                # Per-module Markdown digests (out of NLM Sources)
|   `-- study-sets/               # Flashcards, Anki CSVs, practice drills, cheat sheets
`-- style-guides/                 # Course formatting Style Cards & workflow guides
```

---

## Strict Academic Integrity & Privacy Boundaries

- **Graded Assessments Never Scraped:** Topics matching `Quiz`, `Exam`, `Survey`, `ActivityType: 4`, `/d2l/lms/quizzing/`, or `quickLink?...type=quiz` are blocked before download and logged as `excluded_assessment`.
- **Zero Plaintext Passwords:** Authentication uses your own interactive browser SSO/2FA session.
- **Zero Course Files in Git:** `.gitignore` inside both the plugin repo and every course workspace blocks course PDFs, slides, `.docx` files, `.env`, cookies, and tokens.

---

## Documentation, Extensions & Releases

- **[Latest Release (`v0.5.4`)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Detailed Release Log (`CHANGELOG.md`)](CHANGELOG.md)**
- **[Manifest & CLI Schema](docs/MANIFEST_SCHEMA.md)**: Exact v1 JSON contract for `course_config.json`, `manifest.json`, and `scripts/course_sync.py`.
- **[Extensions Guide](docs/EXTENSIONS.md)**: Build and PR your own Anki exporters, quiz drills, Zotero sync, or custom style packs.
- **[Claude Code Adapter](extensions/claude-code/CLAUDE.md)**: Use the exact same course workspace and scripts directly inside Claude Code.
- **[Contributing Guide](CONTRIBUTING.md)**: Running tests, Python stdlib rules, and rebuilding `ui/dist/panel.html`.

MIT License. See [LICENSE](LICENSE).
