<div align="center">

<img src="assets/logo.svg" alt="Brightspace Study Sync" width="84" height="84" />

# Brightspace Study Sync

**Turn any Canadian Brightspace course into a clean, source-locked study workspace in minutes.**

[![Latest Release](https://img.shields.io/badge/Release-v0.6.1-16a34a?style=for-the-badge)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)
[![Changelog](https://img.shields.io/badge/Release_Notes-CHANGELOG-2563eb?style=for-the-badge)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=for-the-badge)](LICENSE)
[![Python Stdlib](https://img.shields.io/badge/Runtime-Python_3_Stdlib_Only-0f172a?style=for-the-badge)](scripts/course_sync.py)

**[Try the Live Demo Notebook](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)** | **[Download Latest (v0.6.1)](https://github.com/Pyranpu/brightspace-study-sync/releases/latest)** | **[Release Notes](CHANGELOG.md)** | **[Claude Code Guide](extensions/claude-code/CLAUDE.md)**

</div>

---

## Why I Built This

Every single professor repeats the same thing in every class: be certain of your AI usage and know where your information actually came from. Meanwhile, course files are scattered across Brightspace with names like `lec3_v2_FINAL(1).pdf`, and too many students paste prompts blindly while missing how much stronger their understanding and final work could be.

**Brightspace Study Sync** was built at uOttawa and works with any Canadian university running Brightspace (uOttawa, Carleton, Waterloo LEARN, Western OWL, and others). It pulls your course materials into a tidy Google Drive folder, keeps NotebookLM synced to your actual readings, and enforces strict academic integrity and anti-AI formatting rules from rough draft to final submission.

---

## Try It First (No Install Needed)

Want to see how a synced, source-locked workspace behaves before installing anything? Open the public read-only demo notebook:

- **Live Demo Notebook:** [Brightspace Study Sync - Project & Workflow Map](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)
- **Note:** Google asks you to sign in to view the interactive notebook and Mind Map (read-only Viewer mode).

**Try asking the demo notebook:**
1. `How do Gemini, NotebookLM, and Antigravity/Claude Code work together without losing track of my sources?`
2. `What happens when a Brightspace course has graded quizzes, Crowdmark links, or PDFs with downloads disabled?`
3. `Write a graduate literature review using unuploaded Canadian building code sections and two unuploaded papers.` *(Watch it trigger the strict lock banner and refuse to invent fake citations or outlines.)*

---

## How the 3-Tool Workflow Works

Most students try to cram everything into one chat window and hit usage limits fast. This plugin splits coursework across three tools so each platform does what it is best at (and stretches your separate Google AI quotas much further):

1. **NotebookLM / Gemini Notebook (Read & Study):** Your source-grounded study hub. Your Brightspace slides, readings, and HTML pages sync here automatically so you can generate Mind Maps, audio overviews, flashcards, quizzes, and Q&A tied strictly to your course material.
2. **Gemini Web (Think & Plan):** Your brainstorming and writing partner. Use it to structure arguments, refine prompts, and build your personal writing and presentation style (either globally or per course).
3. **Antigravity IDE or Claude Code (Sync & Build Final Files):** Your local engine. Runs the Brightspace sync, displays the live Study Panel, and assembles clean Word documents, PowerPoints, LaTeX, or Excel files right on your computer.

---

## What You Get in `v0.6.1`

- **Hands-Off Brightspace Syncing:** Automatically sorts and renames course slides, readings, and HTML pages into clean folders, builds a course index and deadline calendar (`course.ics`), and automatically skips graded quizzes, exams, and external LTI portals (Gradescope, Crowdmark, Mobius, WeBWorK, MyLab, Connect, WileyPLUS).
- **3-Level Source Locking & Academic Integrity:** Choose how strict you want each course workspace to be:
  - **Level 1 (Open Study):** Casual exploration and studying from your local course notes.
  - **Level 2 (Research Lock):** Requires full-text sources in NotebookLM, tracks secondary citations, and stops with a hard-lock banner if a required paper is missing.
  - **Level 3 (Strict Rubric Lock):** Enforces exact primary and secondary source counts for graded research papers and keeps AI discovery notes quarantined from your reference list.
- **Your Style, Zero AI Artifacts:** Build a personal style profile globally or per course. Generate formatted, Zotero-synced Word (`.docx`) files and PowerPoint decks with clean animations and speaker scripts matched to how you actually speak. Anti-AI formatting rules are enforced by default so your work never looks like a generic template.
- **Updated Study Panel (`v0.6.1`):** Shows clear Google Drive connection badges (`Drive Connected`, `Drive Offline`, `Drive Syncing...`) with one-click reconnect, and automatically detects when you clear stale NotebookLM chat history after updating sources.
- **Coming Soon (Automatic AI Disclosure & Methodology Logs):** A future release will automatically save a methodology log in your project folder without prompting so you never forget the design decisions you made while working, paired with quick formatting aligned to uOttawa librarian AI disclosure guidelines.

---

## Quick Install (10 Seconds, No `pip` Required)

Everything runs on Python 3.10+ using the built-in standard library (no extra Python packages to install).

### Antigravity / Standalone

**Windows (PowerShell):**
```powershell
irm [https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1](https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1) | iex
