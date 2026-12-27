<div align="center">

# Brightspace Study Sync: Setup Guide

**[Home](../README.md)** | **[User Guide](USER_GUIDE.md)** | **[Optional 24/7 Local Bridge](FXCKMCP_BRIDGE.md)** | **[Claude Code Guide](../extensions/claude-code/CLAUDE.md)**

</div>

This linear 15-minute tutorial (`v0.8.2`) takes you from zero to your first organized Brightspace course, NotebookLM hub, and Study Panel launch.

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

**Claude Code & Claude Desktop:** Append `-s -- --target claude` on macOS/Linux, or run `$env:BRIGHTSPACE_INSTALL_TARGET="claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex` on Windows PowerShell. This installs the Claude skills, an auto-generated `start-study-panel` launcher for the Standalone Browser Study Panel (`http://127.0.0.1:9495`), and the optional Chrome Brightspace Bridge (MV3) with direct local file access (see the [Claude Code & Desktop Guide](../extensions/claude-code/CLAUDE.md)). Use `both` for both Antigravity and Claude Code.

</details>

**After installing (Antigravity App 2.x):**
1. **Reload (or open) Antigravity App.**
2. Open **Customizations / Plugins** in the left sidebar, switch to **Installed**, and enable **Brightspace Study Sync**.
3. Start a new chat right away (no project folder needed) and paste `/setup` as the first line of a new chat message.

---

## Step 2: Run `/setup` & Import Your First Course (Works Immediately, Zero Extra Sign-Ins)

Start a new chat (no project folder needed; the default downloads location is `~/Downloads` until you choose a custom folder) and paste this as the first line of a new chat message:

```text
/setup
```

`/setup` runs silent checks and gives you a plain-English menu. Use **Path 1** below for zero extra setup:

- **Path 1: Download Table of Contents ZIP (no extension needed):**
  1. Open your course in Brightspace, go to **Table of Contents**, and click **Download** once to save the full-course `.zip`.
  2. Tell `/setup` you want to import your first course and drop or paste the path to that `.zip`.
  3. Antigravity unzips it locally in seconds, skips graded quizzes and external homework links, sorts your lecture PDFs and HTML pages cleanly into `sources/` and `pages/`, and builds your `COURSE_INDEX.md` and `notebooklm_custom_instructions.txt`.
- **Path 2: Chrome Brightspace Bridge (optional faster 1-click method if installed):** Open **Study Panel -> Settings -> Copy Pair Code** directly in Settings, paste it into the Chrome extension popup (its clickable **Open Study Panel** link follows your custom port if you change it in the collapsed port box), then click **Sync to BSS** right next to a Brightspace **Download** button to sort single files automatically.

*(For full course setup, choosing between **Local + Online (Hybrid)**, **Local Only (Private PC)**, and **Online Only (Browser & Drive)**, and linking NotebookLM in one go, paste `/setupfull course` as the first line of a new chat message. Want a quick tour of every feature first? Paste `/features` as the first line of a new chat message. Claude Code users: run `/course-init <COURSE_CODE>` followed by `/course-ingest`.)*

---

## Step 3: Optional 1-Click Upgrades (NotebookLM, Google Drive & Study Panel)

> **What is the Study Panel?** The Study Panel is your local course dashboard (`http://127.0.0.1:9495` in Standalone mode, or opened inside Antigravity chat). It shows your imported classes as clickable cards, includes a collapsible **What is this Study Panel?** help section with **Launch 6-Step Tour**, lets you turn specific lecture files on or off for NotebookLM, copy your pairing code directly in Settings, and create flashcards or cheat sheets.

Once your first course is organized locally, connect your cloud study tools whenever you are ready:

### Create a NotebookLM Notebook (2 Ways)
- **Automatic (via MCP):** Paste `/setupfull course` as the first line of a new chat message. Antigravity handles the setup, opens the single sign-in click, and creates/links your NotebookLM notebook automatically.
- **Manual (in your browser):** Open `notebooklm.google.com`, click **+ New notebook**, copy the web address at the top of your browser (`https://notebooklm.google.com/notebook/...`), open **Study Panel -> Settings**, paste it into **NotebookLM URL**, and click **Save**.

1. **Upload clean files to NotebookLM & Google Drive:** Upload only primary files from `sources/` and `pages/` (never `COURSE_INDEX.md`, `DEADLINES.md`, or `03-Discovery-Reports/`). Paste `notebooklm_custom_instructions.txt` into **Configure Chat > Custom** so course rules never show up as fake citation chips.
2. **Open Study Panel:** Ask Antigravity `"Open the Study Sources panel"` (or open `http://127.0.0.1:9495` in Standalone mode) to browse your clickable Course Tiles, adjust **Source Rules (Strictness Level)** (`Level 1`, `Level 2`, or `Level 3`), click **Copy Context Packet** when handing off context, or launch the 6-Step Tour anytime.
3. **Optional Companion Tools:** Paste `/setupfull plugins` as the first line of a new chat message only if you later want AnkiConnect, NotebookLM MCP, `tokrim`, or the 24/7 FxckMcp Local Bridge.

![Brightspace Study Sync Course Library](../assets/screenshots/01-course-library.png)

Once synced to NotebookLM, clicking any citation chip highlights the exact verbatim passage in your primary Brightspace source. To preview finished Studio outputs (Flashcards, Mind Maps, Infographics, and Reports) before setting up your own course, open the **[Live Demo Notebook](../README.md#try-it-first-no-install-needed)**.

![NotebookLM Source-Matched Citation Highlighting](../assets/screenshots/13-notebooklm-source-match.png)

---

## Next Steps: Full Playbook & Reference

Ready to go deeper? Everything beyond your first 15 minutes lives in the **[Master User Guide](USER_GUIDE.md)**:
- All **6 core coursework modules** in plain When/Why/How format (Course Import and Screening, Course-Tile Sources Library, NotebookLM Custom Summary and Studio Presets, Anki + Image Occlusion, Cheat Sheets and Interactive Excel Walkthroughs, and Local Slide Figure Extraction with the Word/OMML Compile-and-Verify Drop-Zone).
- The **Google Drive "Ask Gemini" Cheat-Learn Active Practice Loop** (including the 77-exam finding and 7 native Drive controls).
- The daily **"Send to Antigravity"** workflow and **Student Plan Quota & Privacy Survival Box**.
- The optional **24/7 FxckMcp Local Bridge** for standard Gemini Web chats alongside native local folders in Gemini Task chats.
