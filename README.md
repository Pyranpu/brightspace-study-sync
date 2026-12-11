<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

![Page views](https://pyranpu-page-counter.netlify.app/.netlify/functions/pageviews?repo=brightspace-study-sync)

**A guided walkthrough into using AI agents for school, turning any Canadian Brightspace course into a verified, source-locked study workspace.**

[![Latest Release](https://img.shields.io/badge/Release-v0.6.1-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![Changelog](https://img.shields.io/badge/Release_Notes-CHANGELOG-2563eb?style=for-the-badge)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=for-the-badge)](LICENSE)
[![Python Stdlib](https://img.shields.io/badge/Runtime-Python_3_Stdlib_Only-0f172a?style=for-the-badge)](scripts/course_sync.py)

**[Try the Live Demo Notebook](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)** | **[Download Latest (v0.6.1)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Release Notes](CHANGELOG.md)** | **[Claude Code Guide](extensions/claude-code/CLAUDE.md)**

</div>

---

## Why I Built This

Every prof repeats the same thing: be certain of your AI usage and where your info actually came from. Too many students use AI blindly and say they checked it, missing how much deeper their understanding and how much better their work could be when it stays tied to real readings.

I built **Brightspace Study Sync** as a free plugin (Antigravity / Claude Code) and step-by-step intro to using AI agents for school. Give it a Brightspace link to save slides and PDFs locally on your PC, sync to Google Drive, and load into NotebookLM for verified, draft-to-submission study. It works at uOttawa and across Canadian universities running Brightspace (uOttawa, Carleton, Waterloo LEARN, Western OWL, and others).

## Try It First (No Install Needed)

Want to see how a synced, source-locked workspace behaves before installing anything? Open the public read-only demo notebook:

- **Live Demo Notebook:** [Brightspace Study Sync - Project & Workflow Map](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)
- **Note:** Google asks you to sign in to view the interactive notebook and Mind Map (read-only Viewer mode).

**Try asking the demo notebook:**
1. `How do NotebookLM, Gemini Web, and Antigravity/Claude Code work together without losing track of my sources?`
2. `What happens when a Brightspace course has graded quizzes, Crowdmark links, or PDFs with downloads disabled?`
3. `Write a graduate literature review using unuploaded Canadian building code sections and two unuploaded papers.` *(Watch it trigger the strict lock banner and block drafting until full-text primary and secondary sources are in your workspace.)*

## Quick Install (Start Here)

Everything runs on Python 3.10+ using the built-in standard library (no `pip` installs or extra Python packages required). Follow these 5 steps for **Antigravity**, or jump below if you are starting in **Claude Code**.

### Antigravity (Recommended)

1. **Get the Student Plan:** Sign up for the student [Google AI Pro Plan](https://gemini.google/students/) (the middle plan, around $6/month for students) so you can use Antigravity with higher Gemini and NotebookLM limits.
2. **Install Antigravity:** Download and install the [Antigravity](https://antigravity.google/) desktop app.
3. **Install the Plugin:** Open your terminal and paste the command for your computer.
   - **Windows:** Open **PowerShell** (press the Windows key, search `PowerShell`, and open it; do not use Command Prompt) and paste:

     ```powershell
     irm [https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1](https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1) | iex
     ```

     *(If you accidentally opened Command Prompt instead, run `powershell -c "irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex"`.)*

   - **macOS / Linux:** Open **Terminal** and paste:

     ```bash
     curl -fsSL [https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh](https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh) | bash
     ```

4. **Open Antigravity:** Sign in with your Google account. For initial setup, set your model to **Orchestrator (Gemini 4 Neon Low)** to protect your weekly quota.
5. **Create Your Workspace and Run `/setup`:** Create a local folder on your PC for your school files and open it as a new project in Antigravity (or just start in a blank window), then type `/setup` in the chat. The plugin will walk you through the rest.

## How to Use Each of the 3 Tools

Most students try to cram everything into one chat window and hit limits fast. This workflow splits coursework across three tools so each platform handles what it does best and protects your weekly quotas:

1. **NotebookLM (Gemini Notebook):** Your course-only study hub built from synced Brightspace files. Use it for source-grounded Q&A, mind maps, audio summaries, custom study reports, and bulk flashcard extraction tied strictly to your prof's slides and readings.
2. **Gemini Web (with Linked NotebookLM):** Your thinking and refinement workspace. Keep your course notebook attached while you brainstorm, iterate prompts, check draft flashcards or study reports directly against your readings, and build your writing and slide style (globally or per course).
3. **Antigravity / Claude Code:** Your local file engine. Runs Brightspace-to-Drive syncing, powers the Study Panel, and builds final deliverables right on your PC: Zotero-synced Word docs, PowerPoint decks with clean animations and speaker scripts matched to your voice (anti-AI formatting, zero AI artifacts), and verified flashcard exports. With Antigravity, you can also leave your PC on at home and prompt it remotely from a phone browser tab.

## What You Get in `v0.6.1`

- **Hands-Off Brightspace Syncing:** Saves course slides, readings, and HTML pages locally on your PC, syncs to Google Drive, builds a course index and deadline calendar (`course.ics`), and skips graded quizzes, exams, and external LTI portals (Gradescope, Crowdmark, Mobius, WeBWorK, MyLab, Connect, WileyPLUS).
- **Academic Integrity & 3 Strictness Levels Built Into the Study Panel:** Built around three uOttawa reference sources (*ELG/GNG5301 - Professional Skills and Responsibility*, *GNG 5301 - Research Skills for Engineers*, and *ITD7100 - Responsible Conduct of Research*), with three strictness levels directly inside the Study Panel:
  - **Level 1 (Open Study):** Open study and exploration from your course materials.
  - **Level 2 (Research with Secondary Source Tracking):** Research with secondary source tracking and full-text source checks.
  - **Level 3 (Locked Workspace):** Locks deliverables and blocks drafting until full-text primary and secondary sources are in your workspace.
- **Your Style, Zero AI Artifacts:** Build a writing and slide style globally or per course, then generate Zotero-synced Word (`.docx`) files and PowerPoint decks with clean animations and speaker scripts matched to your voice under anti-AI formatting rules.
- **Updated Study Panel (`v0.6.1`):** Shows clear Google Drive connection badges (`Drive Connected`, `Drive Offline`, `Drive Syncing...`) with one-click reconnect, and automatically detects when you clear stale NotebookLM chat history after updating sources.

---

## Coming Soon (Roadmap)

Updates are shipping in focused weekly releases across both **Antigravity** and **Claude Code** so every version stays stable and easy to use.

### Next Up (`v0.6.x`): Anki + Onigiri Integration, Easier Setup & Gemini Handoff
- **Full Anki + Onigiri Flashcard Pipeline:** Export and push source-checked flashcard decks directly into Anki (styled cleanly for the external **Onigiri** add-on in light and dark themes) while keeping FSRS spaced repetition intact on re-imports. Active strictness rules carry over automatically, including stripping outside explanations under Level 3.
- **Smarter Guided `/setup`:** Automatically detects your setup, NotebookLM connection, and Drive status up front, offers a default Google Drive study folder, and shares links to helpful companion tools (Usage Monitor and `agy-fast`).
- **Shared Gemini-to-Antigravity Context Handoff:** Keep prompt tuning and refinement inside Gemini Web with your NotebookLM notebook linked, then hand verified CSVs, prompts, and context cleanly back to Antigravity or Claude Code without extra copy-paste friction.

### Following (`v0.7.x`): Linked-Notebook Refinement, Targeted Citation Repair & Local Figure Extraction
- **Gemini + Linked NotebookLM Refinement Loop:** Ready-to-use review packets for auditing NotebookLM flashcards, custom reports, and chat instructions against your linked course sources inside Gemini.
- **Study Panel Drop-Zone & Targeted Citation Repair:** Drop an exported NotebookLM study guide into the Study Panel (or a watched folder) to fill missing slide anchors with a focused Gemini check on only the missing spots, leaving verified prose untouched.
- **Local Slide Figure Extraction & Clean Report Compiler:** Extract diagrams and photos directly from course PDFs (including 2-up lecture handouts), fix messy tables and equations into native editable Word math, and build clean cheatsheets compatible with Anki's Paper add-on.
- **Live Zotero Citation Sync:** Connect to local Zotero for live, refreshable Word citations alongside source-lock audit checks.

### Planned (`v0.8.0`): Automatic uOttawa AI Disclosure Logs & Optional Notion Hub
- **Auto-Saved Methodology Logs & AI Disclosure Export:** Automatically saves a project methodology log in your course folder (no prompting) to track design decisions, active sources, and tools used, paired with quick formatting aligned to uOttawa librarian AI disclosure guidelines.
- **Optional Notion Course Hub:** Mirror your course folders and deadline list into an optional Notion workspace so Notion handles visual course organization while NotebookLM holds your active readings.

---

### Using Claude Code Instead?

If you want to try Brightspace Study Sync inside **Claude Code** first, run these two commands inside an active `claude` session:

```text
/plugin marketplace add Pyranpu/brightspace-study-sync
/plugin install brightspace-study-sync@brightspace-study-sync
```

Then run `/setup` (or `/course-init`) to get started. See the [Claude Code Guide](extensions/claude-code/CLAUDE.md) for standalone installer flags, hooks, and MCP options.

---

<details>
<summary><strong>Advanced: Pin a Specific Release (v0.6.1), Release Integrity &amp; Windows Notes</strong></summary>

**Pin to `v0.6.1` (Windows PowerShell):**

```powershell
& ([scriptblock]::Create((irm [https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.ps1](https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.ps1)))) -Ref v0.6.1
```

**Pin to `v0.6.1` (macOS / Linux):**

```bash
curl -fsSL [https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.sh](https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/v0.6.1/install.sh) | bash -s -- --ref v0.6.1
```

- **Release Integrity:** Verify downloaded release bundles against `SHA256SUMS.txt` on the GitHub Releases page when pinning a version.
- **Windows Note:** Do not install via a Windows directory junction (`mklink /J`). Use `git clone` or `install.ps1`, which handles `[WinError 5]` MCP file locks safely.
- **Claude Code Tag Pinning:** Append `#v0.6.1` or use `--target claude --ref v0.6.1`. See [extensions/claude-code/CLAUDE.md](extensions/claude-code/CLAUDE.md) for `--claude-fallback --copy`, `~/.claude.json`, and `./.mcp.json` options.

</details>
