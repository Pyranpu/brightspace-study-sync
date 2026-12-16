<div align="center">

# Brightspace Study Sync: Setup Guide

**[Home](../README.md)** | **[User Guide](USER_GUIDE.md)** | **[Optional 24/7 Local Bridge](FXCKMCP_BRIDGE.md)** | **[Claude Code Guide](../extensions/claude-code/CLAUDE.md)**

</div>

---

## 1. Quick Install (10 Seconds, No `pip` Required)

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

**Let Antigravity check your setup or install optional companion tools (copy-ready prompt):**
```text
Run /setup to check my Brightspace Study Sync environment, or run /setupfull plugins if I want to configure optional companion tools (Usage Monitor, Ponytail, AnkiConnect, Zotero, or the optional FxckMcp local bridge).
```

---

## 2. Choose How to Add and Work With a Course (Read This First!)

| Feature | Option 1: Antigravity 1-Click (Recommended First) | Option 2: Gemini Web + Optional FxckMcp Bridge | Option 3: Browser-Only Manual Drive Route |
| :--- | :--- | :--- | :--- |
| **How it works** | Paste your Brightspace Table of Contents (TOC) URL or ZIP; Antigravity screens, sorts, and syncs everything automatically. | Gemini Web reads and edits **both** your jailed local PC course folder and Google Drive in one browser tab. | Download Brightspace TOC ZIP, **unzip locally on your PC**, drag into Drive, and prompt Gemini Web `"I am done, organize it"`. |
| **Manual clicks** | Minimal (1-click course setup) | Zero confirmation clicks for local reads | ~200 confirmation clicks (~13 min) on a full course |
| **File size limit** | Standard local + Drive limits | **50 MB** local bridge body limit, ~91% gzip compression | **10 MB** per-file Drive download limit |
| **Quota & setup** | Uses Antigravity for automated batching | **Zero Antigravity quota** for daily study; Auto-Approve Hints ON | Zero local scripts; browser-only |

**Beginner TL;DR:** Start with **Option 1 (Antigravity 1-Click)** to organize your course in seconds and skip graded quizzes/LTI links automatically. Add **Option 2** anytime via the [Optional 24/7 FxckMcp Bridge Guide](FXCKMCP_BRIDGE.md) if you want Dual-Access Gemini Web for zero-quota daily study.

---

## 3. How the 3 Tools Work Together

Splitting work across three tools keeps each step fast and avoids context limits:

1. **NotebookLM (Gemini Notebook):** Course-only study hub for mind maps, flashcards, audio summaries, and source-cited Q&A.
2. **Gemini Web (Daily Study & Dual-Access Workspace):** Brainstorming, structuring ideas, building writing and slide styles, running the Drive Ask Gemini practice loop, and (when optional FxckMcp is enabled) reading and editing both Google Drive and jailed local PC course files in one browser chat.
3. **Antigravity / Claude Code:** Runs local/Drive sync, builds **Anki + Image Occlusion** decks (`scripts/anki_sync.py`), and generates Zotero-synced Word docs and PowerPoints matched to your voice.

---

## 4. Google Drive "Ask Gemini" Cheat-Learn Active Practice Loop

Reading a Cheat Sheet passively feels productive, yet exams test whether you can apply it to unfamiliar problems under time pressure. Use Google Drive's **Ask Gemini** side panel to run the **Cheat-Learn** active practice loop:

1. Open your synced lecture PDFs folder in Google Drive and launch the **Ask Gemini** side panel.
2. Ask Gemini to generate novel, principle-based problems grounded strictly in your lecture PDFs.
3. Solve each problem using **only your Cheat Sheet** (and official formula sheet if provided), without looking back at the slides.
4. Check your solution against the lecture PDFs, spot missing conditions or sign conventions, and refine those exact gaps on your Cheat Sheet.

- **Visual Walkthrough:** View all 9 step-by-step screenshots in [`GitHub_Tutorial_Assets_Cheat_Sheet_Workflow`](https://drive.google.com/drive/folders/1fXpi4AyXYZo_TvZMxxfmZLuPOPdGfWaC).
- **Honest Model-Escalation Rule:** Start with fast or standard models for routine synthesis and file organization. When derivations, multi-step proofs, or edge cases fail, escalate to a stronger reasoning model or request a second verification pass instead of guessing.

---

## 5. Next Steps & Power-User Guides

- **[Optional 24/7 Local Bridge](FXCKMCP_BRIDGE.md):** Give Gemini Web direct read/edit access to a jailed local PC course folder alongside Google Drive.
- **[User Guide](USER_GUIDE.md):** Full end-to-end documentation covering 3-gate screening, source locking, exam cheat sheet modes, and the optional 5-stage Two-Way Google Drive Sync and `wrap-sync` closeout workflow (`deliverables/PROJECT_RESOURCES.md` + Google Sheet tracker).
- **[Claude Code Guide](../extensions/claude-code/CLAUDE.md):** Setup and command reference for running Brightspace Study Sync inside Claude Code.
