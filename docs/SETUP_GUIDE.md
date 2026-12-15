<div align="center">

# Brightspace Study Sync: Setup Guide

**[Home](../README.md)** | **[User Guide](USER_GUIDE.md)** | **[Claude Code Guide](../extensions/claude-code/CLAUDE.md)**

</div>

---

## 1. Quick Install (10 Seconds, No `pip` Required)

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

## 2. How to Install a New Course Correctly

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

## 3. How the 3 Tools Work Together

Splitting work across three tools keeps each step fast and avoids context limits:

1. **NotebookLM (Gemini Notebook):** Course-only study hub for mind maps, flashcards, audio summaries, and source-cited Q&A.
2. **Gemini Web:** Brainstorming, structuring ideas, building writing and slide styles, and running the Drive Ask Gemini practice loop.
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

- **[User Guide](USER_GUIDE.md):** Full end-to-end documentation covering 3-gate screening, source locking, exam cheat sheet modes, and the optional 5-stage Two-Way Google Drive Sync and `wrap-sync` closeout workflow (`deliverables/PROJECT_RESOURCES.md` + Google Sheet tracker).
- **[Claude Code Guide](../extensions/claude-code/CLAUDE.md):** Setup and command reference for running Brightspace Study Sync inside Claude Code.
