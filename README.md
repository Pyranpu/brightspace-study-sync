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

<br />

<img src="assets/hero-preview.png" alt="Brightspace Study Sync Standalone Dashboard showing Course Workspace, Compile and Verify Drop-Zone, Source Grounding Threshold, and Local Bridge Live" width="900" />

</div>

---

## Why Use This? (And Why Free Antigravity?)

Most students ask an AI chat window to summarize slides or solve practice problems without checking where the answer came from. When formulas, definitions, or page numbers are guessed, studying takes longer and exam confidence drops.

**Brightspace Study Sync** is a free, open-source study plugin for **Google Antigravity** (and Claude Code). If you have never heard of Antigravity, you do not need to know how to code: **Google Antigravity is Google's free desktop AI app**, and you only install it so Gemini can safely organize files on your laptop instead of living trapped in a browser tab.

| Without Antigravity (Browser Only) | With Free Antigravity + Brightspace Study Sync |
| :--- | :--- |
| Download a messy 150 MB Brightspace ZIP, unzip by hand, and drag-and-drop 80 files (~200 clicks / ~13 min per course) | Click **Download** once in Brightspace, drop the ZIP into chat, and sort your entire course in under 60 seconds |
| Syllabus fluff, graded quizzes, and broken LTI links pollute AI citations | Graded quizzes, Crowdmark/Gradescope links, and fluff are stripped out automatically |
| Manually copy-paste prompts and format Word, Excel, and Anki files by hand | Compiles `(FS Pg. 3)` Cheat Sheets, Word study guides, Excel walkthroughs, and Anki decks locally on your PC |
| Easy to burn through paid limits or hit browser file caps | Antigravity does the 30-second heavy lifting on its free tier while daily studying stays free in **NotebookLM** and **Gemini Web** |

Tested across Canadian Brightspace campuses including uOttawa, Carleton, Waterloo LEARN, and Western OWL, it is built for engineering problem sets and expands naturally into memorization-heavy degrees like medicine and biology.

### Why I Built It

I built this for my own engineering and graduate courses because every semester started the same way: downloading a massive Brightspace export, sorting through dozens of duplicate slides and broken quiz links, and fighting AI chat windows that guessed page numbers or invented references. I wanted one place where my course files stayed organized, my study notes pointed back to real pages in my professor's slides, and my daily studying could stay on free tools like NotebookLM and Gemini Web instead of burning through paid limits.

In practice, it cut my start-of-term setup down to a minute, let me pack full 2-page exam cheat sheets by tagging what was already on the official formula sheet (`(FS Pg. X)`) versus what I actually had to memorize (`[MEM]`), turned dense engineering spreadsheets into step-by-step Excel walkthroughs, and kept my graduate literature reviews locked to verified full-text PDFs and live Zotero citations.

---

## Get Started (Free, ~3 Minutes, Zero Coding)

*Prefer to skip Antigravity? You can also run **Standalone Browser Mode** (a local dashboard at `127.0.0.1:9495` paired with free Gemini Web and NotebookLM) using the one-line command under **Alternative Install Options** below.*

**Prerequisites:**
1. **Google Antigravity App (Free):** If you do not have it yet, download **Antigravity App** from **[antigravity.google/download](https://antigravity.google/download/)**. Launch it and click **Continue with Google** using a **personal Gmail account** (avoid `.edu` / school Workspace accounts, which often block consumer apps and student promos).
2. **Python 3.10+:** Install once via `winget install Python.Python.3.12` (Windows), `brew install python@3.12` (macOS), `sudo apt install python3` (Ubuntu/Debian), or [python.org](https://www.python.org/downloads/). Core scripts need zero external packages (the installer also attempts an optional `python-docx` setup for Word exports).

### Step 1: Install Brightspace Study Sync (10 Seconds)

**Windows (PowerShell):** *(Press the Windows key, type `PowerShell`, press Enter, right-click to paste, and press Enter.)*
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux (Terminal):**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
```

### Step 2: Enable & Import Your First Course (Zero Extra Sign-Ins)
1. **Reload (or open) Antigravity App**, open **Customizations / Plugins** in the left sidebar, and enable **Brightspace Study Sync**.
2. Open your starter folder (`Documents\Brightspace-Courses`) as a Project (**Create New Project -> Add Folder**).
3. Start a new chat and type `/setup`.
4. Pick **Import your first Brightspace course** right away (works locally with zero extra sign-ins): in Brightspace, open **Table of Contents**, click **Download** once, and drop the ZIP into chat. Once you see your organized course, `/setup` can connect **NotebookLM** and **Google Drive** in one click whenever you are ready.

<details>
<summary>Alternative Install Options (Standalone Browser Mode without Antigravity, Command Prompt, Claude Code, Pinned v0.7.2 Update & Optional Plugins)</summary>

**Windows Command Prompt (`cmd.exe`):**
```cmd
powershell -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex"
```

**Browser-First Standalone (No Antigravity Needed - Local Dashboard at `127.0.0.1:9495` + Free Gemini Web & NotebookLM):**
```powershell
# Windows (PowerShell)
$env:BRIGHTSPACE_INSTALL_TARGET="standalone"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```
```bash
# macOS / Linux (Bash)
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target standalone
```
*(Add `-InstallAutostart` / `--install-autostart` to start the dashboard silently on login, `-Open` / `--open` to launch `http://127.0.0.1:9495` right away, or run `python scripts/study_panel_mcp.py --serve --background` / `--stop`.)*

**Claude Code:**
- Windows PowerShell: `$env:BRIGHTSPACE_INSTALL_TARGET="claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex` (use `both` for Antigravity + Claude Code).
- macOS / Linux: `curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target claude`

**Update / Reinstall (`v0.7.2` pinned):**
```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.7.2/install.ps1 | iex
```
```bash
# macOS / Linux (Bash)
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.7.2/install.sh | bash -s -- --ref v0.7.2
```

**Optional companion tools (copy-ready prompt inside Antigravity):**
```text
/setupfull plugins
Check my environment and offer to toggle on and install only the optional companion tools I choose (such as AnkiConnect, Zotero, NotebookLM MCP, Notion, tokrim (no-hook), or the optional 24/7 Local Bridge).
```

</details>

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
| **1-Click Course Library** | Organizes your Brightspace Table of Contents ZIP into clean 2-level semester/project folders locally and in Google Drive, skips graded quizzes and external homework portals, and lets you customize visible modules. |
| **Page-Indexed Exam Cheat Sheets** | Cross-references your professor's official formula sheet by exact page number (`(FS Pg. 3)`) and tags formulas to memorize (`[MEM]`) so you never waste space duplicating equations. |
| **Word Study Guide Compilation** | Drop `.md` study notes straight into the dashboard to compile cleanly named `.docx` study guides automatically (using your document heading or filename, with `python-docx` handled during setup). |
| **Cheat-Learn Active Practice** | Pairs your synced lecture PDFs with Google Drive's Ask Gemini side panel so you solve novel practice problems using only your cheat sheet, then patch weak spots. |
| **Anki Flashcards & Image Occlusion** | Turns lecture slides, anatomical diagrams, and key definitions into ready-to-review Anki decks with image occlusion support. |
| **Research & Zotero Pipeline** | Tracks primary and secondary literature, runs automatic OpenAlex/Unpaywall lookups (with optional university library or publisher adapters in local `extensions.json`), keeps Zotero citations intact, and blocks unverified references. |
| **Interactive Excel Walkthroughs** | Builds step-by-step engineering calculation sheets with live recalculation checks and clear visual cues for learning multi-stage problems. |
| **Academic Integrity Built In** | Enforces three study strictness levels in the Study Panel and automatically logs AI usage and design decisions to keep your coursework transparent. |

---

## Dashboard Gallery

See how **Brightspace Study Sync** looks in practice (shown in Standalone Dashboard dark mode with custom accent styling).

| Course Library & 1-Click ZIP Drop | Course Workspace & Compile-and-Verify |
| :---: | :---: |
| ![Course Library and ZIP Drop](assets/screenshots/01-course-library.png)<br />Organize courses by semester or folder and drop Brightspace ZIPs directly in. | ![Course Workspace and Compile Drop-Zone](assets/screenshots/02-course-workspace.png)<br />Launch local modules, drop `.md`/`.tex`/`.xlsx` files to compile, and check grounding. |
| **Source Directory (Local vs. Drive)** | **Queue Studio (NotebookLM Mode)** |
| ![Source Directory Local vs Drive](assets/screenshots/03-source-directory.png)<br />Toggle primary sources, inspect Local vs. Drive counts, and open Studio Outputs. | ![Queue Studio NotebookLM Mode](assets/screenshots/04-queue-studio-notebooklm.png)<br />Pick Quick Presets, check your active source mix, and copy prompts for NotebookLM. |

### Source-Verified NotebookLM Workflow

Every uploaded Brightspace slide and page stays cleanly isolated as a primary source in NotebookLM so every answer links straight back to the exact highlighted paragraph in your course materials. Want to see what finished Studio outputs (Flashcards, Mind Maps, Infographics, and Reports) look like? Open the **[Live Demo Notebook](#try-it-first-no-install-needed)** above.

| Synced NotebookLM Course Hub (17 Primary Sources) | Click Any Citation to Highlight the Exact Course Passage |
| :---: | :---: |
| ![NotebookLM Course Hub](assets/screenshots/11-notebooklm-hub.png)<br />Primary course sources on the left, grounded overview in the center, and Studio outputs on the right. | ![NotebookLM Source Match](assets/screenshots/13-notebooklm-source-match.png)<br />Clicking `View source` opens the exact Brightspace page side-by-side with the cited passage highlighted. |

<details>
<summary>See 8 more screenshots (Citation Hover, Section-Level Matching, Local Bridge Mode, 9 Formats, 14 Languages, Customize Ribbon & Tutorial)</summary>

| Citation Hover Preview | Jump Straight to Highlighted Sections |
| :---: | :---: |
| ![Citation Hover Preview](assets/screenshots/12-notebooklm-citation-hover.png)<br />Hovering any citation chip previews the verbatim course excerpt before opening the source. | ![Highlighted Values Match](assets/screenshots/14-notebooklm-values-match.png)<br />Follow citation chips directly to structured definitions and rubrics inside your primary readings. |
| **Queue Studio (Gemini Web / Local Bridge)** | **Customize Quick-Actions Ribbon** |
| ![Queue Studio Local Bridge Mode](assets/screenshots/05-queue-studio-fxckmcp.png)<br />Switch to `Gemini Web / Local` when the optional FxckMcp bridge is live. | ![Customize Quick Actions Ribbon](assets/screenshots/08-customize-ribbon.png)<br />Show, hide, and reorder your favorite 1-click study shortcuts. |
| **9 Studio Output Formats** | **14 Supported Study Languages** |
| ![9 Studio Output Formats](assets/screenshots/06-studio-formats.png)<br />Briefing Reports, Flashcards, Practice Quizzes, Mind Maps, Audio, Slides, Video, Infographics, and Data Tables. | ![14 Supported Languages](assets/screenshots/07-studio-languages.png)<br />Generate study guides and flashcards in English, French, Spanish, and 11 more languages. |
| **Built-In Walkthrough (Step 1 of 6)** | **Built-In Walkthrough (Step 2 of 6)** |
| ![Interactive Tutorial Step 1](assets/screenshots/09-tutorial-step1.png)<br />Interactive 6-step onboarding tour inside the dashboard. | ![Interactive Tutorial Step 2](assets/screenshots/10-tutorial-step2.png)<br />Step-by-step guidance for navigating course tiles and sources. |

</details>

---

## How Everything Connects

```mermaid
flowchart LR
    BS["Brightspace Course Download (.zip)"] --> AG["Antigravity (Local Setup & Sync)"]
    AG --> NLM["NotebookLM (Source-Locked Study)"]
    AG --> GEM["Gemini Web (Drafting & Practice)"]
    AG -.->|"Advanced"| OPT["Optional Plugins (24/7 Bridge, Anki, Zotero, tokrim)"]
    OPT -.-> NLM
    OPT -.-> GEM
```

<details>
<summary>Full Study & Output Flow (Detailed Architecture)</summary>

```mermaid
flowchart LR
    BS["Brightspace Course Download (.zip)"] --> BSS["Antigravity (Brightspace Study Sync)"]
    BSS --> LOCAL["Local Course Folder"]
    BSS --> DRV["Google Drive (Optional)"]
    LOCAL --> NLM["NotebookLM (Source-Locked Study)"]
    DRV --> NLM
    DRV --> GEM["Gemini Web (Drafting & Practice)"]
    LOCAL <-->|"Optional Bridge / Task-Folders"| GEM
    NLM --> ANKI["Desktop Anki (Flashcards)"]
    LOCAL --> ANKI
    GEM --> OUT["Cheat Sheets, Word, Excel & Zotero"]
    LOCAL --> OUT
    BSS --> LOG["AI Disclosure Log"]
```

</details>

Compare all three workspace modes (**Local + Online Hybrid**, **Local Only**, and **Online Only**) in [Choose Your Workspace Mode](docs/USER_GUIDE.md#choose-your-workspace-mode). For local PC access from Gemini Web, see the side-by-side comparison of **[Optional 24/7 FxckMcp Local Bridge](docs/FXCKMCP_BRIDGE.md)** (all Gemini Web chats) and **[Gemini Task-Folders](https://support.google.com/gemini/answer/17208717?hl=en)** (Task chats only) in [docs/FXCKMCP_BRIDGE.md](docs/FXCKMCP_BRIDGE.md#fxckmcp-vs-gemini-task-folders).

---

## Optional Companion Tools (`/setupfull plugins`)

None of these add-ons are required to organize courses or study with NotebookLM. Toggle on only what you want anytime via `/setupfull plugins`:

| Optional Add-On | What It Adds |
| :--- | :--- |
| **[24/7 Local Bridge (`FxckMcp`)](docs/FXCKMCP_BRIDGE.md)** | Lets standard Gemini Web chats read and organize a jailed local study/project folder directly alongside Google Drive. |
| **[Terminal Output Trimmer (`tokrim` Fork)](https://github.com/Pyranpu/tokrim.git)** | Optional, no-hook tool that trims noisy terminal, test, and git output locally (saving 67% to 97% in Brightspace Study Sync benchmarks) so AI coding quotas last longer. |
| **AnkiConnect & Onigiri** | Pushes verified flashcard decks and image occlusion cards straight into Desktop Anki without resetting your FSRS review history. |
| **Zotero MCP & Notion Hub** | Connects your local Zotero library for strict citation checks and builds an optional relational Notion semester hub. |

---

## Guides & Links

- **[Setup Guide](docs/SETUP_GUIDE.md):** First-15-minute tutorial: 10-second install, menu-first `/setup`, 3-mode workspace choice, and your first NotebookLM + Study Panel launch.
- **[User Guide](docs/USER_GUIDE.md):** Complete 9-module reference, Ask Gemini Cheat-Learn playbook, daily Send-to-Antigravity workflow, Quota & Privacy Survival Box, and optional Two-Way Drive Sync.
- **[Optional 24/7 Local Bridge](docs/FXCKMCP_BRIDGE.md):** Connect standard Gemini Web chats directly to a jailed local PC course folder alongside Google Drive.
- **[Optional Terminal Output Trimmer (`tokrim` Fork)](https://github.com/Pyranpu/tokrim.git):** Plain-English overview, live Brightspace Study Sync benchmark stats, and technical guide.
- **[Claude Code Guide](extensions/claude-code/CLAUDE.md):** Quick overview of what works (and doesn't) with the limited Claude Code adapter, plus install commands.
- **[Release Notes](CHANGELOG.md):** Full version history and release highlights across every version.
