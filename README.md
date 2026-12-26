<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

<br />

<img src="https://pyranpu-page-counter.netlify.app/.netlify/functions/pageviews?repo=brightspace-study-sync" alt="Page views" />

# Brightspace Study Sync

**Make a student plan actually fit a student's needs.**

Turn messy Brightspace courses into exam-ready cheat sheets, flashcards, and source-checked NotebookLM study hubs.

[![Release v0.8.0](https://img.shields.io/badge/RELEASE-V0.8.0-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![License: MIT](https://img.shields.io/badge/LICENSE-MIT-64748b?style=for-the-badge)](LICENSE)
[![Platform: Windows | macOS | Linux](https://img.shields.io/badge/PLATFORM-WINDOWS%20%7C%20MACOS%20%7C%20LINUX-2563eb?style=for-the-badge)](docs/SETUP_GUIDE.md)
[![Cost: Free & Open Source](https://img.shields.io/badge/COST-FREE%20%26%20OPEN%20SOURCE-0f172a?style=for-the-badge)](LICENSE)

**[Setup Guide](docs/SETUP_GUIDE.md)** | **[Try the Live Demo](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)** | **[User Guide](docs/USER_GUIDE.md)** | **[Chrome Bridge](extensions/chrome-brightspace-bridge/README.md)** | **[Optional 24/7 Local Bridge](docs/FXCKMCP_BRIDGE.md)** | **[Download Latest (v0.8.0)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Claude Code Guide](extensions/claude-code/CLAUDE.md)** | **[Android Edition](https://github.com/Pyranpu/brightspace-study-sync-android)**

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

## Get Started (100% Free, ~3 Minutes, Zero Coding)

Everything here works with **free accounts and free apps** (Google Antigravity, NotebookLM, Gemini Web, and Python). *(Optional note: if you ever want higher Gemini or Drive limits, Google's discounted ~$6/month student plan is available as a bonus, but nothing here requires paying.)*

Pick one of the two ways to run it:

| Option | Best For | What You Need |
| :--- | :--- | :--- |
| **Option A: Google Antigravity (Recommended)** | Full automation: drop a Brightspace ZIP into chat and let Antigravity sort files, build cheat sheets, and sync to Drive/NotebookLM. | Free [Google Antigravity App](https://antigravity.google/download/) + Python 3.10+ |
| **Option B: Standalone Browser Mode (No Antigravity)** | Skipping Antigravity completely: runs a local browser dashboard (`http://127.0.0.1:9495`) alongside free Gemini Web and NotebookLM. | Python 3.10+ only |

### Option A: Google Antigravity (Recommended)

1. **Install the two free apps** (skip if you already have them):
   - **[Google Antigravity App](https://antigravity.google/download/)** (sign in with a **personal Gmail**, not a `.edu` school account).
   - **Python 3.10+** ([python.org](https://www.python.org/downloads/), or run `winget install Python.Python.3.12` on Windows / `brew install python@3.12` on macOS).
2. **Run the 10-second installer:**
   - **Windows (PowerShell):** *(Press Windows key -> type `PowerShell` -> Enter -> right-click to paste -> Enter)*
     ```powershell
     irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
     ```
   - **macOS / Linux (Terminal):**
     ```bash
     curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
     ```
3. **Turn it on and import your first course:**
   - Reload **Antigravity App**, open **Customizations / Plugins** in the left sidebar, and enable **Brightspace Study Sync**.
   - Start a new chat right away (no project folder needed; defaults to `~/Downloads` unless you pick a custom folder during `/setup`), and paste `/setup` as the first line of a new chat message (quick check and starter menu). Use `/setupfull course` when you are ready for full course setup and NotebookLM linking, or run `/features` for a quick tour of everything this plugin can do and why it helps.
   - In Brightspace, open **Table of Contents -> Download**, then drop the `.zip` into chat.

### Option B: Standalone Browser Mode (No Antigravity Needed)

1. Make sure **Python 3.10+** is installed ([python.org](https://www.python.org/downloads/)).
2. **Run the standalone installer:**
   - **Windows (PowerShell):**
     ```powershell
     $env:BRIGHTSPACE_INSTALL_TARGET="standalone"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
     ```
   - **macOS / Linux (Terminal):**
     ```bash
     curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target standalone
     ```
3. Open `http://127.0.0.1:9495` in your browser and drop your Brightspace `.zip` into **Course Library** (use with free **NotebookLM** and **Gemini Web**).

**Brightspace -> Study Panel -> NotebookLM (3 quick steps):**
- **Brightspace:** Open your course **Table of Contents -> Download** to save one `.zip` file (no Chrome extension required).
- **Study Panel:** Drop that `.zip` onto **Import Brightspace ZIP** in `http://127.0.0.1:9495` to strip quizzes/fluff and sort clean files into `sources/` and `pages/`.
- **NotebookLM (2 ways to create):** Run `/setupfull course` or `/course-cloud-sync` to create and link your notebook automatically via MCP, OR open `notebooklm.google.com`, click **+ New notebook**, and paste the URL into **Study Panel -> Settings -> NotebookLM URL -> Save**. Upload only the sorted files from `sources/` and `pages/`, and paste `notebooklm_custom_instructions.txt` into **Configure Chat > Custom** so citations stay clean.
- **Study Panel clarity (`v0.8.0`):** Every view now keeps setup help close at hand with a dismissible NotebookLM setup banner, collapsible **What is this Study Panel?** help, **Launch 6-Step Tour**, clear **Source Rules (Strictness Level)** and **Copy Context Packet** labels, and **Copy Pair Code** right inside **Study Panel -> Settings** for the optional Chrome Brightspace Bridge (whose popup link follows your custom port automatically).

### Quick Command Map

Run any command below by pasting it as the first line of a new chat message inside Antigravity (or Claude Code for local commands). Every slash command now ends with a plain-English **What to do next** menu:

| Command | When to Use It |
| :--- | :--- |
| **`/features`** | Quick tour of everything this plugin can do and why it helps. |
| **`/setup`** | Quick first-time check and plain-English starter menu. |
| **`/setupfull course`** | Full course setup, source rules, and NotebookLM linking. |
| **`/brightspace-sync`** | Import a new Brightspace `.zip` or update an existing course. |
| **`/course-cloud-sync`** | Sync your clean lecture files to Google Drive and NotebookLM. |
| **`/notebook-studio`** | Generate flashcards, quizzes, mind maps, or audio on NotebookLM's free quota. |
| **`/study-sets`** | Build page-indexed Cheat Sheets, practice drills, or study guides locally. |

### Out of AGY Usage? Keep Working in Gemini Web (FxckMcp)

When you hit Antigravity's free usage limit mid-exam week, you do not have to stop studying or copy-paste everything by hand:

1. **Before quota runs out (AGY):** Save your current notes or run `/gemini-refine` to stage your next step.
2. **While quota resets (Gemini Web + FxckMcp):** With the optional **[FxckMcp Local Bridge](docs/FXCKMCP_BRIDGE.md)** running, Gemini Web reads and edits your **exact same local study files** just like AGY, spending **zero Antigravity quota**. Keep studying in NotebookLM too (separate free quota pool).
3. **Once quota refreshes (Back to AGY):** Open Antigravity again and pick up right where Gemini Web left off (no re-uploading, no lost progress). See the 3-step loop in **[User Guide Section 4](docs/USER_GUIDE.md#4-daily-send-to-antigravity-workflow)**.

<details>
<summary>Other Install Options (Windows Command Prompt, Pinned v0.8.0 Update, Claude Code & Styling)</summary>

- **Windows Command Prompt (`cmd.exe`):**
  ```cmd
  powershell -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex"
  ```
- **Standalone autostart / background controls:** Add `-InstallAutostart` / `--install-autostart` to launch silently on login, `-Open` / `--open` to open immediately, or run `python scripts/study_panel_mcp.py --serve --background` / `--stop`.
- **Update / Reinstall (`v0.8.0` pinned):**
  - Windows: `irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.8.0/install.ps1 | iex`
  - macOS / Linux: `curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.8.0/install.sh | bash -s -- --ref v0.8.0`
- **Claude Code (limited terminal adapter):** See the [Claude Code Guide](extensions/claude-code/CLAUDE.md).
- **Optional companion plugins:** Run `/setupfull plugins` inside Antigravity to toggle on AnkiConnect, Zotero, NotebookLM MCP, Notion, `tokrim` (no-hook), or the 24/7 Local Bridge.
- **Custom CLI themes & mascots:** Uses neutral blue (`#1A73E8`) and `cat_compact` by default; see [Dual-Track Styling Defaults](docs/USER_GUIDE.md#7-dual-track-styling-defaults).

</details>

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
| **1-Click Course Library & Chrome Bridge** | Organizes Brightspace ZIP exports and single-click Chrome extension downloads (`extensions/chrome-brightspace-bridge/`) into clean 2-level semester folders with inside-file title extraction, `L##-1` / `CH##-1` companion grouping, SHA-256 deduplication, and strict quiz/LTI blocking. |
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
| ![Interactive Tutorial Step 1](assets/screenshots/09-tutorial-step1.png)<br />Interactive 6-step onboarding tour inside the dashboard. | ![Interactive Tutorial Step 2](assets/screenshots/10-tutorial-step2.png)<br />Step-by-step guidance for browsing course tiles and sources. |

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

<details>
<summary>Option B: Standalone Browser Mode (No Antigravity)</summary>

```mermaid
flowchart LR
    BS["Brightspace Course Download (.zip)"] --> DASH["Local Browser Dashboard (127.0.0.1:9495)"]
    DASH --> LOCAL["Local Course Folder"]
    DASH --> COMP["Compile & Verify (Word, Cheat Sheets, Excel)"]
    LOCAL --> NLM["NotebookLM (Source-Locked Study)"]
    LOCAL --> GEM["Gemini Web (Drafting & Practice)"]
    LOCAL <-->|"Optional Bridge / Task-Folders"| GEM
    LOCAL --> ANKI["Desktop Anki (Optional)"]
```

</details>

<details>
<summary>Claude Code Mode (Limited Terminal Only)</summary>

```mermaid
flowchart LR
    BS["Brightspace Course Download (.zip)"] --> CC["Claude Code Terminal + Safety Hooks"]
    CC --> LOCAL["Local Course Folder (Sorted Sources)"]
    CC --> CLI["Local CLI Outputs (Cheat Sheets, Anki, AI Log)"]
    CC -.->|"Manual MCP Setup (Optional)"| MCP["NotebookLM / Google Drive / Zotero MCP"]
```

</details>

Compare all three workspace modes (**Local + Online Hybrid**, **Local Only**, and **Online Only**) in [Choose Your Workspace Mode](docs/USER_GUIDE.md#choose-your-workspace-mode). For local PC access from Gemini Web, see the side-by-side comparison of **[Optional 24/7 FxckMcp Local Bridge](docs/FXCKMCP_BRIDGE.md)** (all Gemini Web chats) and **[Gemini Task-Folders](https://support.google.com/gemini/answer/17208717?hl=en)** (Task chats only) in [docs/FXCKMCP_BRIDGE.md](docs/FXCKMCP_BRIDGE.md#fxckmcp-vs-gemini-task-folders).

---

## Optional Companion Tools (`/setupfull plugins`)

None of these add-ons are required to organize courses or study with NotebookLM. Toggle on only what you want anytime via `/setupfull plugins`:

| Optional Add-On | What It Adds |
| :--- | :--- |
| **[Digital Life Planner (`bss-digital-life-planner`)](https://github.com/Pyranpu/bss-digital-life-planner)** | Standalone local browser schedule, seasonal themes, and 30 animated ASCII Study Buddies (`http://127.0.0.1:9496`), strictly isolated from NotebookLM sources. |
| **[24/7 Local Bridge (`FxckMcp`)](docs/FXCKMCP_BRIDGE.md)** | Lets standard Gemini Web chats read and organize a jailed local study/project folder directly alongside Google Drive. |
| **[Terminal Output Trimmer (`tokrim` Fork)](https://github.com/Pyranpu/tokrim.git)** | Optional, no-hook tool that trims noisy terminal, test, and git output locally (saving 67% to 97% in Brightspace Study Sync benchmarks) so AI coding quotas last longer. |
| **AnkiConnect & Onigiri** | Pushes verified flashcard decks and image occlusion cards straight into Desktop Anki without resetting your FSRS review history. |
| **Zotero MCP & Notion Hub** | Connects your local Zotero library for strict citation checks and builds an optional relational Notion semester hub. |

---

## Honest Limits

- **School Brightspace differences & view-only PDFs:** Brightspace layouts and URL rules vary across universities. View-only PDFs with downloads disabled stay manual, and this tool does not bypass campus permissions.
- **Speed numbers vs. real uploads:** Local ZIP screening and folder sorting typically finish in under a minute on a laptop; cloud uploads to Google Drive and NotebookLM still depend on your internet speed, file sizes, and Google rate limits.
- **Google quotas & browser limits:** Free accounts share Google's standard rate limits, and Gemini Web's Drive reader still has a 10 MB per-file download cap (unzip locally first).
- **Chrome extension setup:** The optional Chrome Brightspace Bridge uses Chrome Developer mode (**Load unpacked**). It runs on Desktop Chrome only and stays off mobile devices, alongside Desktop-only helpers like AnkiConnect and Zotero.
- **Optional export tools:** Core sorting and NotebookLM instructions need only Python 3.10+. Word `.docx` and LaTeX PDF exports need `python-docx` (auto-installed when possible) or a local LaTeX compiler.
- **Verify exam formulas yourself:** Fast AI models are great for drafting and practice drills. Always double-check final equations, units, and sign conventions against your professor's official formula sheet.

---

## Guides & Links

- **[Setup Guide](docs/SETUP_GUIDE.md):** First-15-minute tutorial: 10-second install, menu-first `/setup`, 3-mode workspace choice, and your first NotebookLM + Study Panel launch.
- **[User Guide](docs/USER_GUIDE.md):** Complete 9-module reference, Ask Gemini Cheat-Learn playbook, daily Send-to-Antigravity workflow, Quota & Privacy Survival Box, and optional Two-Way Drive Sync.
- **[Optional 24/7 Local Bridge](docs/FXCKMCP_BRIDGE.md):** Connect standard Gemini Web chats directly to a jailed local PC course folder alongside Google Drive.
- **[Optional Terminal Output Trimmer (`tokrim` Fork)](https://github.com/Pyranpu/tokrim.git):** Plain-English overview, live Brightspace Study Sync benchmark stats, and technical guide.
- **[Claude Code Guide](extensions/claude-code/CLAUDE.md):** Quick overview of what works (and doesn't) with the limited Claude Code adapter, plus install commands.
- **[Release Notes](CHANGELOG.md):** Full version history and release highlights across every version.
