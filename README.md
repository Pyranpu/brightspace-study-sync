<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

**Turn any Brightspace course link into a clean, source-locked AI study workspace in two minutes.**

[![Latest Release](https://img.shields.io/badge/Release-v0.3.0-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![Changelog](https://img.shields.io/badge/Release_Notes-CHANGELOG-2563eb?style=for-the-badge)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=for-the-badge)](LICENSE)
[![Python Stdlib](https://img.shields.io/badge/Runtime-Python_3_Stdlib_Only-0f172a?style=for-the-badge)](scripts/course_sync.py)

**[Download Latest Release (v0.3.0)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Release Notes](CHANGELOG.md)** | **[Extension Contract](docs/EXTENSIONS.md)** | **[Claude Code Adapter](extensions/claude-code/CLAUDE.md)**

</div>

---

Professors scatter slides, PDFs, HTML pages, and embedded handouts with names like `lec3_v2_FINAL(1).pdf`. **Brightspace Study Sync** installs as a zero-dependency Antigravity plugin (and works with Claude Code), walks through a friendly 4-question onboarding once, runs **Mandatory 3-Gate Screening** across your Brightspace course, auto-renames and sorts everything into its own local Project folder, builds fast-recall Markdown summaries (`COURSE_INDEX.md`), syncs optionally to Google Drive and NotebookLM, and opens a live **Study Sources** side-pane tab right alongside Browser and `usage-monitor`.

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

Then enable **Brightspace Study Sync** in Antigravity's Plugins Manager, paste any Brightspace course link, and say:
```text
/brightspace-sync https://your-school.brightspace.com/d2l/home/123456
```

---

## Paste One Link -> Start Making Study Sets

On your very first sync, the plugin asks **4 friendly setup questions** once (saved locally outside git at `~/.brightspace-study-sync/profile.json`):
1. Your preferred local courses folder (`~/Documents/Brightspace-Courses` by default) and display name
2. Your preferred study style (`balanced`, `exam_cram`, `deep_conceptual`, or `flashcards`)
3. Opt-in default for Google Drive backup (`false` unless you want it)
4. Opt-in default for NotebookLM primary-source locking (`false` unless you want it)

From then on, pasting any Brightspace link runs the full pipeline and immediately offers `/study-sets` (Anki CSV flashcards, practice drills, Socratic concept walkthroughs, or one-page cheat sheets).

---

## Key Features

| Feature | What It Solves for Students |
| :--- | :--- |
| **Mandatory 3-Gate Screening** | **Screen 1 (`screen-toc`)** excludes quizzes/exams/surveys before downloading, skips cached weeks, and bookmarks multi-GB raw videos (`.mp4`/`.mov`) instead of filling your disk. **Screen 2** checks PDF/Office magic bytes and blocks expired SSO HTML login redirects disguised as PDFs. **Screen 3** audits sorting, lock hygiene, and generates instant recall summaries. |
| **Deterministic Auto-Renaming** | Turns `lec3_v2_FINAL(1).pdf` into `L03_Topic-Name.pdf` inside `00-Course-Info` through `05-Review`, using Brightspace module titles plus embedded `.docx`/`.pptx`/`.pdf` title sniffing while preserving `locked: true` manual renames across weekly re-syncs. |
| **Study Sources Side-Pane Tab** | Official Antigravity MCP App (`aux_pane` + `global`) compatible with `usage-monitor` (zero Electron CDP injection, zero port or DOM conflict). Shows live Lock Status (`LOCKED · NotebookLM Primary Sources` vs `UNLOCKED`), active quota pool (`NotebookLM API Pool` vs `Antigravity Local`), `3/3 Screens OK` status, and per-source toggles. |
| **Fast-Recall Summaries & Deadlines** | Auto-writes `COURSE_INDEX.md`, per-module digests in `notes/summaries/`, `DEADLINES.md`, and an importable `course.ics` calendar file so Antigravity recalls concepts instantly without re-reading 40 PDFs. |
| **Opt-In Drive 2-Bucket Split & NotebookLM** | Splits Google Drive into flat `NotebookLM-Sources/` (1-click `Ctrl+A` Drive import or sequential Drive-ID linking) and categorized `Extra-Not-In-Notebook/`, keeps rules in `notebooklm_custom_instructions.txt`, and supports two-way `to_remove` + RPC `delete_chat_history`. |
| **Studio Generate & 3-Pool Quota Router** | Collapsible Study Sources drawer triggers all 9 NotebookLM Studio outputs (Flashcards, Quiz, Mind Map, Audio, Video + 6 styles, Slides, Report, Infographic, Data Table) on NotebookLM's separate quota pool, displays cached `5h`/`Wk` usage, and coaches students to spread tasks across Antigravity, NotebookLM, and Gemini Web. |
| **Study Sets & Claude Code Parity** | `/study-sets` generates Anki CSV flashcards, drills, and cheat sheets; `course_sync.py init` auto-scaffolds `.claude/commands/` (`/course-ingest`, `/course-qa`, `/study-sets`, `/style-diff`, `/drive-split`) so Claude Code users get full local testing parity. |

---

## Course Workspace Layout

Each synced course lives in its own Antigravity Project folder outside the plugin repository (`~/Documents/Brightspace-Courses/<COURSE_CODE>/`):

```text
<COURSE_CODE>/
|-- COURSE_INDEX.md               # Master syllabus, module, and file lookup map
|-- DEADLINES.md                  # Parsed course due dates
|-- course.ics                    # Importable calendar deadlines
|-- sync_report.md                # Full 3-gate screening & topic audit ledger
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

- **[Latest Release (`v0.3.0`)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Detailed Release Log (`CHANGELOG.md`)](CHANGELOG.md)**
- **[Manifest & CLI Schema](docs/MANIFEST_SCHEMA.md)**: Exact v1 JSON contract for `course_config.json`, `manifest.json`, and `scripts/course_sync.py`.
- **[Extensions Guide](docs/EXTENSIONS.md)**: Build and PR your own Anki exporters, quiz drills, Zotero sync, or custom style packs.
- **[Claude Code Adapter](extensions/claude-code/CLAUDE.md)**: Use the exact same course workspace and scripts directly inside Claude Code.
- **[Contributing Guide](CONTRIBUTING.md)**: Running tests, Python stdlib rules, and rebuilding `ui/dist/panel.html`.

MIT License. See [LICENSE](LICENSE).
