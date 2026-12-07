# Brightspace Study Sync

A study and research plugin for **Antigravity (AGY)** that connects **Google Drive**, **Gemini**, and **NotebookLM** in one place. Keep all your course files in a single Google Drive folder, toggle sources on or off from a clean sidebar, and generate grounded notes, study guides, and flashcards without burning through your weekly limit.

## Why This Uses 3 Google Tools

If you are on a Google plan (instead of Claude), you get **three separate usage limits** across Gemini, NotebookLM, and Antigravity. Splitting your work across all three keeps you from hitting a wall mid-week:

1. **Gemini (Think and Plan):** Use Gemini to brainstorm, plan your study session, and write the exact prompt you will paste into Antigravity.
2. **NotebookLM (Read and Study):** Keep your readings, slides, and PDFs synced here so heavy reading, study guides, and flashcard generation run on NotebookLM's separate quota.
3. **Antigravity (Build and Edit Files):** Save your Antigravity quota for actual file work, syncing sources, formatting notes, and exporting finished materials.

## Recommended Companion Plugins

Install these two plugins alongside this one for the smoothest experience:
- **AGI-fast:** Speeds up everyday tasks and works directly with this workflow.
- **Usage Monitor:** Tracks your remaining weekly quota and current chat context right in the Antigravity sidebar (open the Usage Monitor icon in your sidebar menu to check both at any time). Keep your chat context low to save quota: start a **new chat** whenever the context meter starts filling up, or run /compact if you need to keep talking in the same thread while preserving your chat context.

## Quick Install

1. Install this plugin inside Antigravity (along with AGI-fast and Usage Monitor):
   - **Windows (PowerShell):** `irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex`
   - **macOS / Linux:** `curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash`
   - **Manual `git clone` (macOS / Linux):** `git clone https://github.com/Pyranpu/brightspace-study-sync.git ~/.gemini/config/plugins/brightspace-study-sync`
   - **Manual `git clone` (Windows PowerShell):** `git clone https://github.com/Pyranpu/brightspace-study-sync.git "$HOME\.gemini\config\plugins\brightspace-study-sync"` (never use a directory junction `mklink /J`, because Antigravity's plugin scanner skips junctions)
2. Enable **Brightspace Study Sync** in your Antigravity extensions menu.
3. Open a **new chat** and paste this exact first message:

```text
/setup
```

## What Happens After You Run /setup

Running /setup walks you through the full setup in plain English:
1. **Shows every slash command** so you know what each command does right away.
2. **Checks your 3-tool setup** (Gemini and NotebookLM). If you have not connected NotebookLM yet, it prompts you to sync it immediately.
3. **Connects Google Drive first** and syncs your files in the background so you can keep learning the plugin instead of waiting on a frozen chat.
4. **Sets up your writing style** (with a trusted built-in starter style ready to use) before you start generating notes or flashcards.

> **Local files stay optional:** You do not need to download your whole library onto your computer. Keep all your sources in one Google Drive folder, and only pull files locally when you are actively editing them on your computer.

## Managing Sources in the Notebook Sidebar

Open the Notebook Sources sidebar in Antigravity to manage your class materials from one hub:
- **Toggle sources on and off:** Turn whole folders/groups or single readings on and off with one click. Your last active selection stays saved automatically.
- **Refresh Notebook:** Sync changes straight from Google Drive using NotebookLM's built-in Drive connection.
- **Run Studio outputs:** Queue a new NotebookLM study guide, briefing, audio overview, or flashcard set, then view the finished output right inside Antigravity.

## Everyday Workflow (How to Save Your Quota)

1. Open **Gemini** and ask it to prepare your task prompt: "Prepare a prompt I can paste into Antigravity to [your goal]."
2. Paste that prompt into **Antigravity** to update files, refresh your Notebook, or pull in a Studio export.
3. For big study jobs (like making hundreds of Anki flashcards), let **NotebookLM** do the heavy lifting first so you do not drain your weekly Antigravity budget.

## Built-In Research Standards

Every summary, note, and flashcard follows strict source grounding: claims and numbers stay tied to your active Notebook sources, and missing or paywalled readings are flagged clearly instead of guessed.
