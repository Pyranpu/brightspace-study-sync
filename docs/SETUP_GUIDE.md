<div align="center">

# Brightspace Study Sync: Setup Guide

**[Home](../README.md)** | **[User Guide](USER_GUIDE.md)** | **[Optional 24/7 Local Bridge](FXCKMCP_BRIDGE.md)** | **[Claude Code Guide](../extensions/claude-code/CLAUDE.md)**

</div>

This linear 15-minute tutorial takes you from zero to your first organized Brightspace course, NotebookLM hub, and Study Panel launch.

---

## Step 1: 10-Second Install (No `pip` Required)

Everything runs on Python 3.10+ (install from [python.org](https://www.python.org/downloads/) or `winget install Python.Python.3.12` on Windows) using the built-in standard library with zero external Python packages.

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

---

## Step 2: Menu-First `/setup` Check & Workspace Mode Choice

Open Antigravity (or Claude Code) and paste this prompt to run the menu-first setup check:

```text
Run /setup to check my Brightspace Study Sync environment, or run /setupfull plugins if I want to configure optional companion tools (Usage Monitor, Ponytail, AnkiConnect, Zotero, or the optional FxckMcp local bridge).
```

During setup, pick the workspace mode that fits your device and study habits:

| Workspace Mode | How It Works | Manual Clicks & Friction | File Size & Quota Notes |
| :--- | :--- | :--- | :--- |
| **Local + Online (Hybrid)** *(Recommended)* | Antigravity 1-Click organizes your Brightspace ZIP locally and syncs to Google Drive + NotebookLM. Add optional FxckMcp anytime so Gemini Web reads/edits both local PC files and Drive in one tab. | Minimal (1-click course setup); zero confirmation clicks for local reads with optional FxckMcp | Uses Antigravity for initial setup and heavy builds; **zero Antigravity quota** for daily reading/drafting via optional [FxckMcp Bridge](FXCKMCP_BRIDGE.md) (50 MB body limit, ~91% gzip) |
| **Local Only (Private PC)** | Keeps your course folder (`sources/`, `pages/`), Anki decks, Zotero citations, and local slide figure extraction strictly offline on your PC. | Minimal (1-click local setup) | Zero cloud uploads; no Google Drive or NotebookLM account required |
| **Online Only (Browser & Drive)** | Download Brightspace TOC ZIP, **unzip locally on your PC**, drag into Google Drive, and prompt Gemini Web `"I am done, organize it"`. | ~200 confirmation clicks (~13 min) on a full course | **10 MB** per-file Drive download limit; zero local scripts |

---

## Step 3: Antigravity 1-Click Course Import

1. Open your course in Brightspace, go to **Table of Contents**, and click **Download** once to save the full-course ZIP.
2. In Antigravity, run `/setupfull course` (or paste the copy-ready prompt below) and point it to your downloaded ZIP and course folder:

```text
Run /setupfull course to screen my downloaded Brightspace Table of Contents ZIP, skip graded quizzes and LTI links, organize files into sources/ and pages/, and build COURSE_INDEX.md and notebooklm_custom_instructions.txt.
```

3. Antigravity unzips locally, skips graded assessments (`excluded_assessment`), sorts lecture slides and HTML pages, and builds your `COURSE_INDEX.md` and `notebooklm_custom_instructions.txt` (`<= 9,500` characters).

---

## Step 4: First NotebookLM + Study Panel Launch

1. **NotebookLM:** Create a course notebook, upload only primary files from `sources/` and `pages/` (never `COURSE_INDEX.md`, `DEADLINES.md`, or `03-Discovery-Reports/`), and paste `notebooklm_custom_instructions.txt` into **Configure Chat > Custom**.
2. **Study Panel:** Open the **Study Sources** panel in Antigravity to view your clickable Course Tile, verify your strictness level (`Level 1`, `Level 2`, or `Level 3`), and copy grounded context packets or Studio presets.
3. **Optional 24/7 Dual-Access Bridge:** If you want Gemini Web to read and edit your local course folder alongside Google Drive without spending Antigravity quota, follow the [Optional 24/7 Local Bridge Guide](FXCKMCP_BRIDGE.md).

---

## Next Steps: Full Playbook & Reference

Ready to go deeper? Everything beyond your first 15 minutes lives in the **[Master User Guide](USER_GUIDE.md)**:
- All **9 shipped modules** in plain When/Why/How format (Cheat Sheets, Anki + Image Occlusion, Local Slide Figure Extraction, Word/OMML Compile-and-Verify Drop-Zone, Style Matching, Live Zotero, Notion Hub, and Auto AI Disclosure Logs).
- The **Google Drive "Ask Gemini" Cheat-Learn Active Practice Loop** (including the 77-exam finding and 7 native Drive controls).
- The daily **"Send to Antigravity"** workflow and **Student Plan Quota & Privacy Survival Box**.
- Optional Power-User Upgrades (**FxckMcp Local Bridge** and **Automated Two-Way Drive & Sheets Sync**).
