<div align="center">

# Brightspace Study Sync: Setup Guide

**[Home](../README.md)** | **[User Guide](USER_GUIDE.md)** | **[Optional 24/7 Local Bridge](FXCKMCP_BRIDGE.md)** | **[Claude Code Guide](../extensions/claude-code/CLAUDE.md)**

</div>

This linear 15-minute tutorial takes you from zero to your first organized Brightspace course, NotebookLM hub, and Study Panel launch.

---

## Step 1: Choose Your Free Setup Path (No `pip` Required)

Everything runs on Python 3.10+ (`winget install Python.Python.3.12` on Windows, `brew install python@3.12` on macOS, `sudo apt install python3` on Ubuntu/Debian, or [python.org](https://www.python.org/downloads/)) using the built-in standard library with zero external Python packages.

### Path 1: Browser-First Standalone (Zero Antigravity, Zero Student Plan)
Best if you want to use free **Gemini Web** and **NotebookLM** with a private local dashboard (`http://127.0.0.1:9495`) where you can drop Brightspace ZIPs, toggle sources, copy Custom Instructions, compile `.md`/`.tex`/`.xlsx` files, and push Anki cards directly:

```powershell
# Windows (PowerShell)
$env:BRIGHTSPACE_INSTALL_TARGET="standalone"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```
```bash
# macOS / Linux (Bash)
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target standalone
```
Run the printed `start-study-panel` command (or add `-InstallAutostart` / `--install-autostart`) and open `http://127.0.0.1:9495`. Drop your Brightspace Table of Contents `.zip` onto **Import Brightspace ZIP** in Course Library to create your first course immediately, organize classes with **+ New Folder**, and switch between `Local (N)` and `Drive (N)` in the Source Directory.

### Path 2: Extended Free-Tier Setup (Antigravity / Claude Code Full Experience)
Best if you want automated Drive/NotebookLM sync and in-IDE workflows on Antigravity's free-tier quota:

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
*(Claude Code users: append `-s -- --target claude` on macOS/Linux, or run `$env:BRIGHTSPACE_INSTALL_TARGET="claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex` on Windows PowerShell. Use `both` for both.)*

**After installing:** Reload Antigravity and enable **Brightspace Study Sync** under **Plugins / Extensions** before starting your first chat.

---

## Step 2: Menu-First `/setup` Check & Workspace Mode Choice

Open Antigravity (or Claude Code) and paste this prompt to run the menu-first setup check (it also checks Google Drive and NotebookLM and offers to install or connect any missing piece on your approval):

```text
/setup
Check my Brightspace Study Sync environment and walk me through any missing connections one step at a time.
```

*(Optional companion tools such as Usage Monitor, Ponytail, agy-fast, AnkiConnect, or Zotero: run `/setupfull plugins` on Line 1 to toggle on and install only what you want.)*

During setup, pick the workspace mode that fits your device:
- **Local + Online (Hybrid)** *(Recommended)*: Antigravity organizes your Brightspace ZIP locally in seconds and syncs to Google Drive and NotebookLM.
- **Local Only (Private PC)**: Keeps your course folder (`sources/`, `pages/`), Anki decks, Zotero citations, and slide figure extraction strictly offline on your PC.
- **Online Only (Browser & Drive)**: Best for Chromebooks or locked-down lab PCs without local scripts (unzip your Brightspace ZIP locally first to avoid Drive's 10 MB limit).

For the full speed, click-count, and quota breakdown across all three modes, see [Choose Your Workspace Mode](USER_GUIDE.md#choose-your-workspace-mode).

---

## Step 3: Antigravity 1-Click Course Import

1. Open your course in Brightspace, go to **Table of Contents**, and click **Download** once to save the full-course ZIP.
2. In Antigravity, paste this prompt (keeping `/setupfull course` bare on Line 1) and point it to your downloaded ZIP and course folder:

```text
/setupfull course
Screen my downloaded Brightspace Table of Contents ZIP, skip graded quizzes and LTI links, organize files into sources/ and pages/, and build COURSE_INDEX.md and notebooklm_custom_instructions.txt.
```

3. Antigravity extracts your ZIP locally, skips graded assessments (`excluded_assessment`), sorts lecture slides and HTML pages, and builds your `COURSE_INDEX.md` and `notebooklm_custom_instructions.txt` (`<= 9,500` characters).
*(Claude Code users: run `/course-init <COURSE_CODE>` followed by `/course-ingest` inside your course folder.)*

---

## Step 4: First NotebookLM + Study Panel Launch

1. **NotebookLM:** Create a course notebook, upload only primary files from `sources/` and `pages/` (never `COURSE_INDEX.md`, `DEADLINES.md`, or `03-Discovery-Reports/`), and paste `notebooklm_custom_instructions.txt` into **Configure Chat > Custom**.
2. **Study Panel:** Ask Antigravity: `"Open the Study Sources panel"` to view your clickable Course Tile, verify your strictness level (`Level 1`, `Level 2`, or `Level 3`), and copy grounded context packets or Studio presets.

---

## Next Steps: Full Playbook & Reference

Ready to go deeper? Everything beyond your first 15 minutes lives in the **[Master User Guide](USER_GUIDE.md)**:
- All **9 shipped modules** in plain When/Why/How format (Cheat Sheets, Anki + Image Occlusion, Local Slide Figure Extraction, Word/OMML Compile-and-Verify Drop-Zone, Style Matching, Live Zotero, Notion Hub, and Auto AI Disclosure Logs).
- The **Google Drive "Ask Gemini" Cheat-Learn Active Practice Loop** (including the 77-exam finding and 7 native Drive controls).
- The daily **"Send to Antigravity"** workflow and **Student Plan Quota & Privacy Survival Box**.
- Optional Power-User Upgrades (**FxckMcp Local Bridge** for standard Gemini Web chats, alongside native local folders in Gemini Task chats, plus **Automated Two-Way Drive & Sheets Sync**).
