<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

**Turn messy Brightspace courses into exam-ready cheat sheets, flashcards, and source-checked NotebookLM study hubs.**

[![Release v0.7.0](https://img.shields.io/badge/RELEASE-V0.7.0-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![License: MIT](https://img.shields.io/badge/LICENSE-MIT-64748b?style=for-the-badge)](LICENSE)
[![Platform: Windows | macOS](https://img.shields.io/badge/PLATFORM-WINDOWS%20%7C%20MACOS-2563eb?style=for-the-badge)](docs/SETUP_GUIDE.md)
[![Cost: Free & Open Source](https://img.shields.io/badge/COST-FREE%20%26%20OPEN%20SOURCE-0f172a?style=for-the-badge)](LICENSE)

**[Setup Guide](docs/SETUP_GUIDE.md)** | **[Try the Live Demo](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)** | **[User Guide](docs/USER_GUIDE.md)** | **[Download Latest (v0.7.0)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Claude Code Guide](extensions/claude-code/CLAUDE.md)**

</div>

<!-- <p align="center"><img src="assets/hero-preview.png" alt="Brightspace Study Sync Study Panel and Cheat Sheet preview" width="800" /></p> -->

---

## Why Use This?

Most students ask an AI chat window to summarize slides or solve practice problems without checking where the answer came from. When formulas, definitions, or page numbers are guessed, studying takes longer and exam confidence drops.

**Brightspace Study Sync** is a free, open-source plugin for Antigravity and Claude Code. It organizes your Brightspace slides, readings, and course pages locally, syncs them to Google Drive, and loads them into NotebookLM so every explanation, cheat sheet entry, and flashcard stays tied to your actual course files.

Tested across Canadian Brightspace campuses including uOttawa, Carleton, Waterloo LEARN, and Western OWL, it is built for engineering problem sets and expands naturally into memorization-heavy degrees like medicine and biology.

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

## Try It First (No Install Needed)

Open the public read-only demo notebook to see how a synced, source-locked workspace behaves before installing anything:

- **Live Demo Notebook:** [Brightspace Study Sync - Project & Workflow Map](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)
- **Note:** Google asks you to sign in to view the interactive notebook and Mind Map (read-only Viewer mode).

**Try asking the demo notebook:**
1. `How do NotebookLM, Gemini Web, and Antigravity/Claude Code work together without losing track of my sources?`
2. `What happens when a Brightspace course has graded quizzes, Crowdmark links, or PDFs with downloads disabled?`
3. `Write a graduate literature review using unuploaded Canadian building code sections and two unuploaded papers.` *(Watch it trigger the strict lock banner and block drafting until full-text primary and secondary sources are in your workspace.)*

---

## Get Started (10 Seconds)

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
```

**Next step:** Follow the **[Setup Guide](docs/SETUP_GUIDE.md)** to add your first course, connect Google Drive and NotebookLM, and run your first Cheat-Learn practice session.

Out of the box, Brightspace Study Sync uses a neutral blue accent (`#1A73E8`), a compact 3-line ASCII cat banner (`cat_compact`), and clear text status labels that work cleanly in both Windows terminals and the Study Sources panel.

<details>
<summary>Optional: Customize CLI theme, accent color, or mascot outside Git</summary>

Personal overrides are saved outside the repository (`~/.config/brightspace-study-sync/style.json` or `PLUGIN_DATA/style.json`) so plugin updates never overwrite them:

```bash
python scripts/course_sync.py style init --global
python scripts/course_sync.py style preset minimal --global
python scripts/course_sync.py style set panel.accent_hex "#1A73E8" --global
```

- **Presets:** `cat_compact` (default: cat banner with colored status dots), `minimal` (no mascot, tighter output), `plain` (Plain Mode: ASCII-only `[OK]`/`[!]` markers with no mascot or emoji, also offered during `/setup`).
- **Environment flags:** `NO_COLOR=1`, `TERM=dumb`, `BSS_STYLE_PRESET`, `BSS_GLYPH_MODE=ascii|unicode|auto`.
- **Custom mascot file:** Set `mascot_file` to a relative path inside your personal config directory (capped at 6 lines and 24 display columns; invalid or external paths fall back to the built-in cat).

</details>

---

## Guides & Links

- **[Setup Guide](docs/SETUP_GUIDE.md):** 10-second install, course import routes, 3-tool workflow, and Cheat-Learn practice loop.
- **[User Guide](docs/USER_GUIDE.md):** Full reference for 3-gate screening, source locking, exam cheat sheet modes, and optional Two-Way Drive Sync.
- **[Claude Code Guide](extensions/claude-code/CLAUDE.md):** Using Brightspace Study Sync inside Claude Code.
- **[Release Notes](CHANGELOG.md):** Full version history and v0.7.0 highlights.
