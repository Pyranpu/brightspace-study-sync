<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

**Make a student plan actually fit a student's needs.**

Turn messy Brightspace courses into exam-ready cheat sheets, flashcards, and source-checked NotebookLM study hubs.

[![Release v0.7.2](https://img.shields.io/badge/RELEASE-V0.7.2-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![License: MIT](https://img.shields.io/badge/LICENSE-MIT-64748b?style=for-the-badge)](LICENSE)
[![Platform: Windows | macOS | Linux](https://img.shields.io/badge/PLATFORM-WINDOWS%20%7C%20MACOS%20%7C%20LINUX-2563eb?style=for-the-badge)](docs/SETUP_GUIDE.md)
[![Cost: Free & Open Source](https://img.shields.io/badge/COST-FREE%20%26%20OPEN%20SOURCE-0f172a?style=for-the-badge)](LICENSE)

**[Setup Guide](docs/SETUP_GUIDE.md)** | **[Try the Live Demo](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)** | **[User Guide](docs/USER_GUIDE.md)** | **[Optional 24/7 Local Bridge](docs/FXCKMCP_BRIDGE.md)** | **[Download Latest (v0.7.2)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Claude Code Guide](extensions/claude-code/CLAUDE.md)**

</div>

---

## Why Use This?

Most students ask an AI chat window to summarize slides or solve practice problems without checking where the answer came from. When formulas, definitions, or page numbers are guessed, studying takes longer and exam confidence drops.

**Brightspace Study Sync** is a free, open-source plugin for Antigravity and Claude Code. It organizes your Brightspace slides, readings, and course pages locally, syncs them to Google Drive, and loads them into NotebookLM so every explanation, cheat sheet entry, and flashcard stays tied to your actual course files.

Tested across Canadian Brightspace campuses including uOttawa, Carleton, Waterloo LEARN, and Western OWL, it is built for engineering problem sets and expands naturally into memorization-heavy degrees like medicine and biology.

---

## Get Started (Two Free Paths)

**Single Prerequisite:** Python 3.10+ (`winget install Python.Python.3.12` on Windows, `brew install python@3.12` on macOS, `sudo apt install python3` on Ubuntu/Debian, or [python.org](https://www.python.org/downloads/)). Zero `pip` packages or API keys are required.

### Path 1: Browser-First Standalone (No Antigravity, No Student Plan Needed)
Run the Study Sources dashboard directly in any local browser tab at `http://127.0.0.1:9495` alongside free **Gemini Web** and **NotebookLM** (with optional 24/7 [FxckMcp Local Bridge](docs/FXCKMCP_BRIDGE.md)):

```powershell
# Windows (PowerShell)
$env:BRIGHTSPACE_INSTALL_TARGET="standalone"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```
```bash
# macOS / Linux (Bash)
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target standalone
```
*(Add `-InstallAutostart` / `--install-autostart` to start the local dashboard silently on login, `-Open` / `--open` to launch `http://127.0.0.1:9495` right away, or run `python scripts/study_panel_mcp.py --serve --background` / `--stop` to manage it without keeping a console window open.)*

### Path 2: Extended Free-Tier Setup (Antigravity / Claude Code Full Experience)
Install as a native Antigravity or Claude Code plugin on free-tier quota (daily reading stays in Gemini Web + NotebookLM so weekly Antigravity quota lasts):

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**Windows (Command Prompt / `cmd.exe`):**
```cmd
powershell -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex"
```

**macOS / Linux (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
```
*(Claude Code users: append `-s -- --target claude` on macOS/Linux, or run `$env:BRIGHTSPACE_INSTALL_TARGET="claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex` on Windows PowerShell. Use `both` to install for both Antigravity and Claude Code.)*

**Update / Reinstall (`v0.7.2` pinned):**
```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.7.2/install.ps1 | iex
```
```bash
# macOS / Linux (Bash)
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.7.2/install.sh | bash -s -- --ref v0.7.2
```

**What happens next:**
1. **Reload Antigravity** and enable **Brightspace Study Sync** under **Plugins / Extensions** (first-time only).
2. Start a new chat and run `/setup` to see your live status table and guided menu (finish connecting Drive/NotebookLM, switch display style, or link your first course).
3. Follow the **[Setup Guide](docs/SETUP_GUIDE.md)** to import your first Brightspace course and run your first Cheat-Learn practice loop.

**Optional companion tools (copy-ready prompt):**
```text
/setupfull plugins
Check my environment and offer to toggle on and install only the optional companion tools I choose (such as Usage Monitor, Ponytail, agy-fast, AnkiConnect, Zotero, NotebookLM MCP, Notion, or the optional 24/7 Local Bridge).
```

Out of the box, Brightspace Study Sync uses a neutral blue accent (`#1A73E8`), a compact 3-line ASCII cat banner (`cat_compact`), and clear text status labels. For custom CLI themes, accent colors, or mascots, see [Dual-Track Styling Defaults](docs/USER_GUIDE.md#7-dual-track-styling-defaults).

---

## Try It First (No Install Needed)

Open the public read-only demo notebook to see how a synced, source-locked workspace behaves before installing anything:

- **Live Demo Notebook:** [Brightspace Study Sync - Project & Workflow Map](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)
- **Note:** Google asks you to sign in to view the interactive notebook and Mind Map (read-only Viewer mode).

**Try asking the demo notebook:**
1. `How do NotebookLM, Gemini Web, and Antigravity/Claude Code work together without losing track of my sources?`
2. `What happens when a Brightspace course has graded quizzes, Crowdmark links, or PDFs with downloads disabled?`
3. `Write a graduate literature review using unuploaded Canadian building code sections and two unuploaded papers.` *(Watch it trigger the strict lock banner and block drafting until full-text primary and secondary sources are in your workspace.)*

---

## Top Modules

| Module | What It Does |
| :--- | :--- |
| **1-Click Course Library** | Downloads and organizes your Brightspace Table of Contents into clean local and Google Drive folders while skipping graded quizzes and external homework portals. |
| **Page-Indexed Exam Cheat Sheets** | Cross-references your professor's official formula sheet by exact page number (`(FS Pg. 3)`) and tags formulas to memorize (`[MEM]`) so you never waste space duplicating equations. |
| **Cheat-Learn Active Practice** | Pairs your synced lecture PDFs with Google Drive's Ask Gemini side panel so you solve novel practice problems using only your cheat sheet, then patch weak spots. |
| **Anki Flashcards & Image Occlusion** | Turns lecture slides, anatomical diagrams, and key definitions into ready-to-review Anki decks with image occlusion support. |
| **Research & Zotero Pipeline** | Tracks primary and secondary literature, keeps Zotero citations intact, and prevents unverified or fabricated references from entering your drafts. |
| **Interactive Excel Walkthroughs** | Builds step-by-step engineering calculation sheets with live recalculation checks and clear visual cues for learning multi-stage problems. |
| **Academic Integrity Built In** | Enforces three study strictness levels in the Study Panel and automatically logs AI usage and design decisions to keep your coursework transparent. |

---

## How Everything Connects

```mermaid
flowchart LR
    BS["Brightspace 1-Click TOC ZIP"] --> BSS["Brightspace Study Sync"]
    BSS --> LOCAL["Jailed Local Course Folder"]
    BSS --> DRV["Google Drive"]
    DRV --> NLM["NotebookLM (Sources)"]
    DRV --> GEM["Gemini Web"]
    LOCAL <-->|"Optional 24/7 Local Bridge"| GEM
    BSS --> ANKI["Desktop Anki"]
    BSS --> ZOT["Word & Zotero"]
    BSS --> LOG["AI Disclosure Log"]
```

Compare all three workspace modes (**Local + Online Hybrid**, **Local Only**, and **Online Only**) in [Choose Your Workspace Mode](docs/USER_GUIDE.md#choose-your-workspace-mode), or add the [Optional 24/7 Local Bridge](docs/FXCKMCP_BRIDGE.md) so standard Gemini Web chats can read and edit your local folder with zero Antigravity quota (complemented by native local folders in Gemini Task chats).

---

## Guides & Links

- **[Setup Guide](docs/SETUP_GUIDE.md):** First-15-minute tutorial: 10-second install, menu-first `/setup`, 3-mode workspace choice, and your first NotebookLM + Study Panel launch.
- **[User Guide](docs/USER_GUIDE.md):** Complete 9-module reference, Ask Gemini Cheat-Learn playbook, daily Send-to-Antigravity workflow, Quota & Privacy Survival Box, and optional Two-Way Drive Sync.
- **[Optional 24/7 Local Bridge](docs/FXCKMCP_BRIDGE.md):** Connect standard Gemini Web chats directly to a jailed local PC course folder alongside Google Drive.
- **[Claude Code Guide](extensions/claude-code/CLAUDE.md):** Using Brightspace Study Sync inside Claude Code.
- **[Release Notes](CHANGELOG.md):** Full version history and v0.7.2 highlights (standalone browser mode with `--background` / `--stop`, 2-level Course Library folders, Customize Modules, Local/Drive counts + context bar, 3-mode host clarity, default starter figure & whitespace QA rules, and Task-chat vs. FxckMcp guidance).
