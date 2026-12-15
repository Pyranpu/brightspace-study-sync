<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

**Turn any Canadian Brightspace course into a verified, source-locked study workspace in 10 seconds.**

[![Latest Release](https://img.shields.io/badge/Release-v0.7.0-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![Changelog](https://img.shields.io/badge/Release_Notes-CHANGELOG-2563eb?style=for-the-badge)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=for-the-badge)](LICENSE)
[![Python Stdlib](https://img.shields.io/badge/Runtime-Python_3_Stdlib_Only-0f172a?style=for-the-badge)](scripts/course_sync.py)

**[User Guide](docs/USER_GUIDE.md)** | **[Try the Live Demo Notebook](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)** | **[Download Latest (v0.7.0)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Release Notes](CHANGELOG.md)** | **[Claude Code Guide](extensions/claude-code/CLAUDE.md)**

</div>

---

## Why This Exists and Who It Is For

Most students ask an AI chat window to summarize slides or solve problems without checking where the answer came from. You get faster results and deeper understanding when every explanation, formula reference, and flashcard stays tied to your actual course files.

**Brightspace Study Sync** is a free plugin for Antigravity and Claude Code. It downloads your Brightspace slides, readings, and HTML pages locally, syncs them to Google Drive, and loads them into NotebookLM for verified study. It is engineering-tested at uOttawa and across Canadian universities running Brightspace (uOttawa, Carleton, Waterloo LEARN, Western OWL), and it expands naturally into theory and memorization-heavy degrees such as medicine through **Anki + Image Occlusion** (`scripts/anki_sync.py`).

### Academic Integrity Built In

Every course workspace follows uOttawa academic integrity principles (*ELG/GNG5301 - Professional Skills and Responsibility* and *GNG 5301 - Research Skills for Engineers*) with three strictness levels inside the Study Panel:

- **Level 1 (Open Study):** Open study and exploration grounded in your course materials.
- **Level 2 (Research with Secondary Source Tracking):** Research mode with secondary source tracking and full-text source checks.
- **Level 3 (Locked Workspace):** Locks deliverables and blocks drafting until full-text primary and secondary sources are present in your workspace.
- **Auto-Saved AI Disclosure Logs (`scripts/methodology_log.py`):** Automatically records design decisions and AI usage in your project folder, formatted for uOttawa librarian AI disclosure guidelines.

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

## Quick Install (10 Seconds, No `pip` Required)

Everything runs on Python 3.10+ using the built-in standard library with zero external Python packages.

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
```

---

## Flagship Feature (`v0.7.0`): Page-Indexed Cheat Sheets

When a professor provides an official exam formula sheet, copying those equations onto your allowed cheat sheet wastes half your page. Brightspace Study Sync uses **Page-Indexed Official Formula Sheet Cross-Reference Tagging** so your cheat sheet contains zero duplicated equations.

- **Cross-Reference Tagging (`(FS Pg. X)` + `[MEM]`):** Equations already on the official formula sheet are indexed by exact page number (`(FS Pg. 3)`), while formulas you must memorize are marked `[MEM]`.
- **Default Zero-Redundancy Print-Ready (2-Page Landscape):** Built for strict uOttawa exam rules with symbolic-only layout and zero worked examples.
- **Standalone Print-Ready:** Full symbolic reference when no official formula sheet is provided for the exam.
- **Digital-Only Vertical (Portrait):** Scrollable vertical Cheat Sheet designed for digital review on a laptop or tablet.

---

## How to Install a New Course Correctly

You can ingest a new Brightspace course using either the automated Antigravity route or the 10-second manual route:

### Option 1: 1-Click Antigravity TOC ZIP Route (Recommended)
Run the Antigravity course sync against your Brightspace Table of Contents (TOC) URL. Antigravity downloads the full-course archive, screens out graded quizzes and external LTI portals (Gradescope, Crowdmark, Mobius, WeBWorK, MyLab, Connect, WileyPLUS), organizes files locally, and batches Drive and NotebookLM uploads automatically.

### Option 2: 10-Second Manual Route (Gemini Web)
1. Open your Brightspace **Table of Contents** and click **Download** once for the full-course ZIP.
2. **Unzip locally on your PC** first to avoid Gemini Web's 10 MB per-file Google Drive download limit.
3. Drag and drop the unzipped course folder into your Brightspace Google Drive folder.
4. Prompt Gemini Web: `"I am done, organize it"`.

### Two-Option Quota Selector Trade-Off
- **Option 1 (Antigravity Default):** Uses automated batching to organize files, upload to Drive, and sync NotebookLM sources with minimal manual clicks.
- **Option 2 (Gemini Web Manual Route):** Requires manual Drive confirmation clicks during organization (roughly ~200 clicks / ~13 minutes on a full-semester course).

---

## Google Drive "Ask Gemini" Cheat-Learn Active Practice Loop

Reading a Cheat Sheet passively feels productive, yet exams test whether you can apply it to unfamiliar problems under time pressure. Use Google Drive's **Ask Gemini** side panel to run the **Cheat-Learn** active practice loop:

1. Open your synced lecture PDFs folder in Google Drive and launch the **Ask Gemini** side panel.
2. Ask Gemini to generate novel, principle-based problems grounded strictly in your lecture PDFs.
3. Solve each problem using **only your Cheat Sheet** (and official formula sheet if provided), without looking back at the slides.
4. Check your solution against the lecture PDFs, spot missing conditions or sign conventions, and refine those exact gaps on your Cheat Sheet.

- **Visual Walkthrough:** View all 9 step-by-step screenshots in [`GitHub_Tutorial_Assets_Cheat_Sheet_Workflow`](https://drive.google.com/drive/folders/1fXpi4AyXYZo_TvZMxxfmZLuPOPdGfWaC).
- **Honest Model-Escalation Rule:** Start with fast or standard models for routine synthesis and file organization. When derivations, multi-step proofs, or edge cases fail, escalate to a stronger reasoning model or request a second verification pass instead of guessing.

---

## How the 3 Tools Work Together

Splitting work across three tools keeps each step fast and avoids context limits:

1. **NotebookLM (Gemini Notebook):** Course-only study hub for mind maps, flashcards, audio summaries, and source-cited Q&A.
2. **Gemini Web:** Brainstorming, structuring ideas, building writing and slide styles, and running the Drive Ask Gemini practice loop.
3. **Antigravity / Claude Code:** Runs local/Drive sync, builds **Anki + Image Occlusion** decks (`scripts/anki_sync.py`), and generates Zotero-synced Word docs and PowerPoints matched to your voice.

---

<details>
<summary><strong>Optional Power-User Setup: Two-Way Google Drive Sync &amp; <code>wrap-sync</code></strong></summary>

If you maintain custom course scripts, style guides, or multi-device deliverables across Google Drive and local folders, you can enable the optional 5-stage Two-Way Google Drive Sync and `wrap-sync` closeout workflow.

- Tracks created or modified deliverables in `deliverables/PROJECT_RESOURCES.md` and mirrors them to a Google Sheet tracker.
- Pushes verified local artifacts back to Drive and tags applied spec revisions automatically.
- **Full Setup:** See [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) for the complete 5-stage configuration guide.

</details>
