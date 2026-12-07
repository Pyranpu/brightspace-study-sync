---
name: setup
description: Interactive first-time setup for the 3-tool study workflow (Gemini, NotebookLM, Antigravity), showing all active slash commands and saving your personal preferences.
---

# Setup

Use this skill when the user invokes `/setup` or asks to configure the 3-tool study workflow for the first time.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py"` on Windows PowerShell.

## Step 1: Print the Welcome and Quick Setup Check

When `/setup` is invoked, output the **exact** message below verbatim so the user sees all active slash commands and the 4 setup questions immediately:

```markdown
**Welcome! Let's get your 3-tool study workflow running.**

**How Your 3 Google Tools Work Together**
If you are on a Google plan (instead of Claude), you get **three separate usage limits**:
1. **Gemini (Think and Plan):** Brainstorm and ask Gemini to write the exact prompt to paste into Antigravity.
2. **NotebookLM (Read and Study):** Keep your readings synced here so heavy reading, study guides, and flashcards run on NotebookLM's separate quota.
3. **Antigravity (Build and Edit Files):** Save AGY quota strictly for actionable file work, syncing, and formatting.

*Tip: Open the **Usage Monitor** icon in your Antigravity sidebar to keep an eye on your weekly quota and chat context. Keep chat context low by starting a new chat when it fills up, or run /compact to keep talking in the same thread.*

**Available Slash Commands**
- `/setup`: Walks through this 4-step workflow setup and saves your study defaults. Example: `/setup`
- `/brightspace-sync`: Pulls a Brightspace course into a clean workspace, skips graded quizzes, and writes module summaries and deadlines. Example: `/brightspace-sync https://your-school.brightspace.com/d2l/home/123456`
- `/course-cloud-sync`: Mirrors your primary course files to Google Drive and links them into a NotebookLM notebook. Example: `/course-cloud-sync`
- `/notebook-studio`: Runs flashcards, quizzes, mind maps, audio, slides, or reports on NotebookLM's separate quota. Example: `/notebook-studio generate flashcards for weeks 1 to 4`
- `/study-sets`: Builds Anki CSV flashcards, practice drills, walkthroughs, or cheat sheets from your synced readings. Example: `/study-sets build a midterm cheat sheet`
- `/build-course-style`: Turns course rubrics or sample reports into a reusable formatting Style Card and checks `.docx` edits. Example: `/build-course-style`

**Built-In Research Foundation**
This plugin is built on strict source grounding: every claim, figure, and citation stays tied to your active Notebook sources, and missing or paywalled readings are flagged clearly instead of guessed.

**Quick Setup Check (Reply with your answers below):**
1. Are you using **Gemini** on a Google plan, or are you running on **Claude**?
2. Do you already have **NotebookLM** connected, or should we sync and connect it right now? *(If no, immediately launch the NotebookLM sync/connect flow right here before moving on.)*
3. Which **single Google Drive folder** holds your course or research sources? *(Start syncing Drive in the background right away so the user can keep learning the plugin without waiting on a frozen chat. Keep local file downloads optional.)*
4. Would you like to start with the built-in trusted writing style right away, or add your own local writing-style reference files first?
```

## Step 2: Handle the User's Replies

Process the 4 replies in order without blocking the chat on long transfers:

1. **Q1 (Gemini vs. Claude plan):** Record their AI plan preference in your session response. Remind Gemini users to draft prompts in Gemini Web, study in NotebookLM, and save Antigravity for file work.
2. **Q2 (NotebookLM connection):**
   - If the user says they are not connected yet (`no`), immediately call `notebooklm` MCP `server_health` before moving on.
   - If `authenticated` is `false` or the server needs login, call `auth_setup(show_browser=true)` right away so they can sign in, then verify with `server_health`.
   - If already connected, run a quick `server_health` check if needed and continue.
3. **Q3 (Single Google Drive folder):**
   - When the user names or pastes a single Google Drive folder, locate it via `gdrive readonly ls` and start syncing or indexing it in the background right away so the user can keep reading and using the plugin without waiting on a frozen chat.
   - Keep local file downloads optional unless the user explicitly asks to download files to disk.
4. **Q4 (Writing style preference):**
   - If they pick the built-in trusted writing style, record it and point them to `skills/build-course-style/references/default-starter-style.md` (they can run `/build-course-style` anytime to tailor a course-specific Style Card).
   - If they prefer their own local reference files, ask for those paths (or scan the folder they provide) to build their local Style Card.

## Step 3: Save Personal Defaults

Check any existing profile first with `course_sync.py profile-show`, then save the user's preferences using only valid flags supported by `course_sync.py profile-init`:

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py profile-init \
  --name "<OPTIONAL_NAME>" \
  --root "<COURSES_ROOT>" \
  --study-style "<balanced|exam_cram|deep_conceptual|flashcards>" \
  [--drive-enabled] \
  [--notebooklm-enabled --lock-mode strict_notebooklm] \
  [--include-videos]
```

Valid `--study-style` values are `balanced`, `deep_conceptual`, `exam_cram`, and `flashcards`. Valid `--lock-mode` values are `local_only`, `local_and_notebooklm`, and `strict_notebooklm`. Pass `--drive-enabled` when they configure a Google Drive folder, and pass `--notebooklm-enabled --lock-mode strict_notebooklm` when they want NotebookLM source locking enabled by default.
