<div align="center">

# Brightspace Study Sync: Setup Guide

**[Home](../README.md)** | **[User Guide](USER_GUIDE.md)** | **[Optional 24/7 Local Bridge](FXCKMCP_BRIDGE.md)** | **[Claude Code Guide](../extensions/claude-code/CLAUDE.md)**

</div>

This linear 15-minute tutorial takes you from zero to your first organized Brightspace course, NotebookLM hub, and Study Panel launch.

---

## Step 0: Get Google Antigravity (Free, Zero Coding Required)

If you already have **Google Antigravity App** installed, jump straight to Step 1.

1. Visit **[antigravity.google/download](https://antigravity.google/download/)** and download **Antigravity App** for Windows, macOS, or Linux (you do not need the standalone IDE, CLI, or SDK).
2. Run the installer, launch **Antigravity App**, and click **Continue with Google**.
3. Sign in with your **personal Gmail account** (avoid `.edu` or school Workspace accounts, which often block consumer apps and student promos).
4. Make sure **Python 3.10+** is installed (`winget install Python.Python.3.12` on Windows, `brew install python@3.12` on macOS, `sudo apt install python3` on Ubuntu/Debian, or [python.org](https://www.python.org/downloads/)). Core scripts need zero external packages.

---

## Step 1: Install Brightspace Study Sync (10 Seconds)

**Windows (PowerShell):** *(Press the Windows key, type `PowerShell`, press Enter, right-click to paste, and press Enter.)*
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux (Terminal):**
```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash
```

<details>
<summary>Other Install Paths (Command Prompt, Standalone Browser Mode without Antigravity, or Claude Code)</summary>

**Windows Command Prompt (`cmd.exe`):**
```cmd
powershell -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex"
```

**Browser-First Standalone (No Antigravity Needed - Local Dashboard at `127.0.0.1:9495`):**
```powershell
# Windows (PowerShell)
$env:BRIGHTSPACE_INSTALL_TARGET="standalone"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```
```bash
# macOS / Linux (Bash)
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target standalone
```
Run the printed `start-study-panel` command (or add `-InstallAutostart` / `--install-autostart`) and open `http://127.0.0.1:9495`. Drop your Brightspace Table of Contents `.zip` onto **Import Brightspace ZIP** in Course Library to create your first course immediately.

**Claude Code:** Append `-s -- --target claude` on macOS/Linux, or run `$env:BRIGHTSPACE_INSTALL_TARGET="claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex` on Windows PowerShell. Use `both` for both.

</details>

**After installing (Antigravity App 2.x):**
1. **Reload (or open) Antigravity App.**
2. Open **Customizations / Plugins** in the left sidebar, switch to **Installed**, and enable **Brightspace Study Sync**.
3. Open your starter folder (`Documents\Brightspace-Courses`) as a Project (**Create New Project -> Add Folder**).

---

## Step 2: Run `/setup` & Import Your First Course (Works Immediately, Zero Extra Sign-Ins)

Start a new chat inside your `Brightspace-Courses` project and type:

```text
/setup
```

`/setup` runs silent checks and gives you a plain-English menu starting with **Import your first Brightspace course**:

1. Open your course in Brightspace, go to **Table of Contents**, and click **Download** once to save the full-course ZIP.
2. Tell `/setup` you want to import your first course and drop or paste the path to that ZIP.
3. Antigravity unzips it locally in seconds, skips graded quizzes and external homework links, sorts your lecture PDFs and HTML pages cleanly into `sources/` and `pages/`, and builds your `COURSE_INDEX.md` and `notebooklm_custom_instructions.txt`.

*(For full multi-course setup or choosing between **Local + Online (Hybrid)**, **Local Only (Private PC)**, and **Online Only (Browser & Drive)**, you can also run `/setupfull course` on Line 1. Claude Code users: run `/course-init <COURSE_CODE>` followed by `/course-ingest`.)*

---

## Step 3: Optional 1-Click Upgrades (NotebookLM, Google Drive & Study Panel)

Once your first course is organized locally, connect your cloud study tools whenever you are ready:

1. **NotebookLM & Google Drive:** Ask `/setup` to connect **NotebookLM** or **Google Drive** one step at a time (it installs prerequisites and opens the single sign-in click for you). In NotebookLM, upload only primary files from `sources/` and `pages/` (never `COURSE_INDEX.md`, `DEADLINES.md`, or `03-Discovery-Reports/`) and paste `notebooklm_custom_instructions.txt` into **Configure Chat > Custom**.
2. **Study Panel:** Ask Antigravity `"Open the Study Sources panel"` to view your clickable Course Tiles, check your strictness level (`Level 1`, `Level 2`, or `Level 3`), and copy grounded context packets or Studio presets.
3. **Optional Companion Tools:** Run `/setupfull plugins` on Line 1 only if you later want AnkiConnect, Zotero, Notion, or the 24/7 Local Bridge.

![Brightspace Study Sync Course Library](../assets/screenshots/01-course-library.png)

Once synced to NotebookLM, clicking any citation chip highlights the exact verbatim passage in your primary Brightspace source. To preview finished Studio outputs (Flashcards, Mind Maps, Infographics, and Reports) before setting up your own course, open the **[Live Demo Notebook](../README.md#try-it-first-no-install-needed)**.

![NotebookLM Source-Matched Citation Highlighting](../assets/screenshots/13-notebooklm-source-match.png)

---

## Next Steps: Full Playbook & Reference

Ready to go deeper? Everything beyond your first 15 minutes lives in the **[Master User Guide](USER_GUIDE.md)**:
- All **9 shipped modules** in plain When/Why/How format (Cheat Sheets, Anki + Image Occlusion, Local Slide Figure Extraction, Word/OMML Compile-and-Verify Drop-Zone, Style Matching, Live Zotero, Notion Hub, and Auto AI Disclosure Logs).
- The **Google Drive "Ask Gemini" Cheat-Learn Active Practice Loop** (including the 77-exam finding and 7 native Drive controls).
- The daily **"Send to Antigravity"** workflow and **Student Plan Quota & Privacy Survival Box**.
- Optional Power-User Upgrades (**FxckMcp Local Bridge** for standard Gemini Web chats, alongside native local folders in Gemini Task chats, plus **Automated Two-Way Drive & Sheets Sync**).
