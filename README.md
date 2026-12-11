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

---

## Try It First (No Install Needed)

Want to see how a synced, source-locked workspace behaves before installing anything? Open the public read-only demo notebook:

- **Live Demo Notebook:** [Brightspace Study Sync - Project & Workflow Map](https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c)
- **Note:** Google asks you to sign in to view the interactive notebook and Mind Map (read-only Viewer mode).

**Try asking the demo notebook:**
1. `How do NotebookLM, Gemini Web, and Antigravity/Claude Code work together without losing track of my sources?`
2. `What happens when a Brightspace course has graded quizzes, Crowdmark links, or PDFs with downloads disabled?`
3. `Write a graduate literature review using unuploaded Canadian building code sections and two unuploaded papers.` *(Watch it trigger the strict lock banner and block drafting until full-text primary and secondary sources are in your workspace.)*

---

## How to Use Each of the 3 Tools

Most students try to cram everything into one chat window and hit limits fast. This workflow splits work across three tools so each one does what it is best at:

1. **NotebookLM (Gemini Notebook):** Course-only study hub for mind maps, flashcards, audio summaries, and Q&A from synced Brightspace files.
2. **Gemini Web:** Brainstorm, structure ideas, and build your writing and slide style (globally or per course).
3. **Antigravity / Claude Code:** Runs local/Drive sync and builds Zotero-synced Word docs and PowerPoints on your PC with clean animations and speaker scripts matched to your voice (anti-AI formatting, zero AI artifacts). With Antigravity, you can also leave your PC on at home and prompt it remotely from a phone browser tab.

---

## What You Get in `v0.6.1`

- **Hands-Off Brightspace Syncing:** Saves course slides, readings, and HTML pages locally on your PC, syncs to Google Drive, builds a course index and deadline calendar (`course.ics`), and skips graded quizzes, exams, and external LTI portals (Gradescope, Crowdmark, Mobius, WeBWorK, MyLab, Connect, WileyPLUS).
- **Academic Integrity:** Built around three main uOttawa reference sources (*ELG/GNG5301 - Professional Skills and Responsibility*, *GNG 5301 - Research Skills for Engineers*, *ITD7100 - Responsible Conduct Research*), with three levels right inside the study panel:
- **3 Strictness Levels Built Into the Study Panel:**
  - **Level 1 (Open Study):** Open study and exploration from your course materials.
  - **Level 2 (Research with Secondary Source Tracking):** Research with secondary source tracking and full-text source checks.
  - **Level 3 (Locked Workspace):** Locks deliverables and blocks drafting until full-text primary and secondary sources are in your workspace.
- **Your Style, Zero AI Artifacts:** Build a writing and slide style globally or per course, then generate Zotero-synced Word (`.docx`) files and PowerPoint decks with clean animations and speaker scripts matched to your voice under anti-AI formatting rules.
- **Updated Study Panel (`v0.6.1`):** Shows clear Google Drive connection badges (`Drive Connected`, `Drive Offline`, `Drive Syncing...`) with one-click reconnect, and automatically detects when you clear stale NotebookLM chat history after updating sources.
- **Coming Soon:** Auto-saved methodology logs in your project folder (no prompting) to track design decisions, formatted for uOttawa librarian AI disclosure guidelines.

---

## Quick Install (10 Seconds, No `pip` Required)

Everything runs on Python 3.10+ using the built-in standard library (no extra Python packages to install).

### Antigravity / Standalone

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```
