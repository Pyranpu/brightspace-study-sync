---
name: setup
description: Guided setup and live connection check for your study workspace; checks NotebookLM, Google Drive, Zotero, Notion, companion plugins, Claude MCP configs, and Style Reference.
argument_hint: "[optional checks]"
allowed_tools: Bash, Read
---

# Setup

Use this skill when the user invokes `/setup` or asks to verify, fix, or configure their study workflow.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py"` on Windows PowerShell.

**Strict Agent-Only Guardrail:** Everything inside Step A, Step C branching logic, and tool call notes is strictly internal to the agent. NEVER print internal instructions, tool names, conditional hints, or parenthetical branching notes (such as `(If no, launch...)`, `(Start syncing...)`, or `(Only suggest Anki if...)`) in your reply to the user. Run all checks silently first, then write a warm, clear, student-friendly response.

**Line-1-Only & Honest Model-Escalation Guardrails:** Keep `/setup` lightweight (designed to run on Neon Low / fast models). Detect Gemini vs. Claude statefully without asking survey questions, run Drive and NotebookLM pre-checks silently, and propose the default Drive study root cleanly. Keep any prompt/trigger handoff bare on Line 1 only. When a task needs heavy environment installation, full course bulk onboarding, or multi-stage research-paper setup, honestly recommend `/setupfull` or a higher-tier model rather than straining a lightweight session.

## Step A: Mandatory Silent Checks (Before Printing Anything)

Run all six checks silently before writing a single word to the user:

1. **Runtime platform:** Detect whether the active session is running **Gemini on a Google plan** (Antigravity Gemini tools, `notebooklm` MCP, `list_plugin_accounts`, Gemini system context) or **Claude** (`CLAUDE.md` / Claude Code environment). Never ask "Are you using Gemini on a Google plan, or are you running on Claude?" as a survey question.
2. **NotebookLM connection:** Call `notebooklm` MCP `server_health` to check whether the server is reachable and `authenticated` is `true`. If `authenticated` is `true`, also call `notebook_list` to confirm live access. Never ask the user to tell you to check NotebookLM.
3. **Gemini web bridge readiness:**
   - Check whether the `browser` subagent is available in this Antigravity session (or whether the session is running in Claude Code local-packager fallback mode).
   - Run `python "<plugin>/scripts/gemini_refine.py" state --workspace "<active_workspace>"` (or inspect `sync.gemini_web` in `course_config.json` / `.brightspace-sync/gemini_state.json`) to see whether a Gemini thread URL is already pinned or `sign_in_needed` is set.
4. **Companion plugins (`usage-monitor`, `agy-fast`, and `ponytail`):** Check whether `~/.gemini/config/plugins/usage-monitor`, `~/.gemini/config/plugins/agy-fast`, and `~/.gemini/config/plugins/ponytail` exist on disk. Also inspect the active workspace scope (`course_folder`, `main_plugin_repo`, or `out_of_folder`).
5. **Notion plugin availability:** Check whether `~/.gemini/config/plugins/notion` exists or whether `notion-search` / `notion-create-pages` tools are available in the session.
6. **Google Drive, saved profile, and Style Reference:**
   - Call `list_plugin_accounts` to check if `gdrive` is signed in.
   - Run `python "<plugin>/scripts/course_sync.py" profile-show` (using the platform path above) to inspect `courses_root`, `study_style`, `drive_enabled`, `drive_folder_id`, `drive_folder_name`, `notebooklm_enabled`, and `lock_mode`.
   - Check the active workspace or `courses_root` for any existing `course_config.json` with a linked `root_folder_id` / `drive_folder_id` or `drive_folder_name`.
   - Check for any existing Style Card (`style-guides/*.md` in the course workspace or `~/.gemini/config/plugins/match-my-writing-style`), and confirm `skills/build-course-style/references/default-starter-style.md` is ready as the built-in fallback.

## Step B: Crisp Live Status Snapshot & Clean Commands

Run `python "<plugin>/scripts/course_sync.py" setup-check --workspace-dir "<active_workspace>"` first and paste its stdout directly as live Markdown in your chat response (NEVER wrap the entire CLI output in an outer code block, and do not rewrite or reformat the table prose). The built-in text mascot is self-contained inside `ui_style.py` and does not require any external Atom plugin.

Present a warm, readable, student-friendly snapshot built from the real Step A findings. Include these parts in order, keeping every line natural and free of developer jargon:

1. **System Check:** Show a concise status list (`Ready`, `Needs setup`, or `Optional / not installed` plus a short, helpful detail such as connected email, folder name, or missing item) for:
   - **NotebookLM (`notebooklm-mcp-cli`):** Show `Ready`, `Cookie refresh needed (every 2-4 weeks)`, or setup steps pointing to maintained **`notebooklm-mcp-cli`** (replacing archived `PleasePrompto` packages).
   - **Zotero (`54yyyu/zotero-mcp` Optional):** Check for Zotero + **`54yyyu/zotero-mcp`** (`zotero-mcp install-skill`, Streamable HTTP or stdio transport) plus `zotero-format-metadata` / `ZoteroCiteLinker` for clean DOI/CSL metadata hygiene.
   - **Claude Code & Desktop MCP Configs:** On Claude Code/Desktop, note exact MCP config paths (`~/.claude.json` for user/local MCP config and `./.mcp.json` for project-shared servers), plus optional GA **Claude in Chrome** (vs. `.sync_staging/` and `gemini_refine.py --claude-fallback --copy` on API-key/WSL/ZDR setups; NEVER write `CLAUDE_CODE_ENABLE_CFC=1` into project settings).
   - **Gemini Web Bridge** (show `Ready` when a Gemini thread or browser bridge is available, `Sign-in on first use` when no session is cached yet, or `Local packager fallback` on Claude Code)
   - **Google Drive**
   - **Notion Master Semester Hub (Optional)** (mention Marketplace ID `antigravity-plugins-partners/plugin/notion` only if Notion is missing and relevant; note saved theme or hub URL when configured)
   - **Usage Monitor** (if missing, include `https://github.com/yuhuan-dev/antigravity-usage-monitor` with a crisp 1-line reason: shows your remaining weekly quota and current chat context right in the Antigravity sidebar)
   - **`agy-fast`** (if missing, include `https://github.com/INK-Q/agy-fast` with a crisp 1-line reason: batches searches, reads, and edits so everyday Antigravity tasks run faster and use less quota)
   - **Ponytail (Optional)** (if missing, note it is an external companion plugin that adds `/ponytail` and `/ponytail-review` for fast implementation and final-pass code reviews; never treat `/ponytail-review` as built in)
   - **Style Reference** (note whether a custom Style Card is active or the built-in starter style is ready)
2. **Workspace Scope (Two-Project Model, 2 to 3 lines):**
   - Brightspace Study Sync is built around dedicated per-course folders inside `Brightspace-Courses` (open one `<COURSE_CODE>/` folder per class in Antigravity so Study Sources, `manifest.json`, and notes stay isolated).
   - Plugin-wide updates or edits beyond a single course belong in the main `Brightspace Link to Antigravity` plugin workspace, not inside an individual course folder.
3. **Quota & Context Tip (3 short lines max, tailored to the detected runtime):**
   - **If Gemini on a Google plan is detected:** Gemini plans and refines your prompts, NotebookLM handles heavy course reading and Studio outputs on its own quota, and Antigravity handles your local files. Check **Usage Monitor** in the sidebar to keep an eye on weekly quota and chat context. Start a **new chat** when context gets full, or run `/compact` to keep going in the same thread.
   - **If Claude is detected:** Claude plans prompts and handles local course workspaces and study outputs; `/gemini-refine` packages your feedback locally so you can refine prompts in Gemini web, and starting a fresh chat or running `/compact` keeps long study sessions lean.
4. **What You Can Do Next (Clean Student Commands):**
   Do NOT list `/setup` inside this command list, and do NOT include `/study-sets` in the default pitch. Keep the descriptions warm and concrete, grouped cleanly by quota pool:
   - **Plan and refine on Gemini's quota:**
     - **`/gemini-refine`**: Package your latest Antigravity output and rough feedback comments, refine them on Gemini web into a clean, bare-trigger execution prompt, and preview it here before running anything.
   - **Read, sync, and study on NotebookLM's quota:**
     - **`/brightspace-sync` + `/course-cloud-sync`**: Pull your Brightspace course files into a clean workspace with auto-summaries and deadlines, and keep active readings synced in Google Drive and **NotebookLM**.
     - **`/notion-hub`**: Roll all synced Brightspace courses into one visual **Master Notion Semester Hub** (Course Gallery, unified Upcoming/Calendar/No Due Date views, and per-course pages) using built-in themes or a starter template.
     - **`/notebook-studio`**: Create flashcards, quizzes, mind maps, audio overviews, slides, or reports directly on NotebookLM's separate compute quota.
   - **Keep your personal voice and formatting:**
     - **`/build-course-style`**: Drop in a past lab report, assignment rubric, or slide deck so the plugin learns your writing and formatting habits for future notes, slides, figures, Word docs, and Excel sheets. (Your style reference is always checked first before generating any study material.)
   - **Full onboarding and environment setup:**
     - **`/setupfull <plugins|course|paper>`**: Run full companion-plugin and MCP installation (`plugins`), full course onboarding with the Two-Option Quota Selector and optional Brightspace TOC ZIP unzip (`course`), or multi-stage research-paper scaffolding (`paper`).
5. **Short Footer Line:** End the overview section with one brief line letting the student know they can run `/setup` anytime for a fast connection check, or `/setupfull` for full plugin, course, or research-paper onboarding.

**Agent Rule for Flashcards & Anki (Never Print as a Rule):**
- Route flashcards to **NotebookLM** (`/notebook-studio`) by default.
- Only casually suggest Anki (`/study-sets`) in three cases: (a) the user hits trouble syncing NotebookLM and still wants flashcards, (b) the user is detected on **Claude**, or (c) the user explicitly asks for an Anki deck.

**Do NOT include** any "Built-In Research Foundation" or "Source Grounding" blocks in `/setup` output (those live in `README.md`).

## Step C: Guided One-Step-at-a-Time Setup (Never a Multi-Question Survey)

Only guide the user through what still needs attention from Step A. Handle **one clear step at a time**, waiting for their reply before moving to the next item:

1. **If NotebookLM is not connected:**
   Make connecting NotebookLM **Step 1** right away. Offer to open sign-in right now, and when they say yes, call `auth_setup(show_browser=true)` and re-check `server_health` once they finish signing in.
2. **If NotebookLM is ready, set up the root Google Drive study folder (Priority 1 storage setup, ahead of local `courses_root`):**
   - If `gdrive` is not signed in yet, ask the student to connect Google Drive in the Plugins Manager first, then continue once connected.
   - If `gdrive` is signed in but no root study folder (`drive_folder_id`) is saved in their profile yet, make dedicating a root **Google Drive** study folder (for example, `Brightspace Study Hub`) the primary storage step for all courses. Ask whether they want it created at the top of Drive or inside an existing folder. Once confirmed, create it with `gdrive mutate mkdir`, save it to their profile via `course_sync.py profile-init --drive-enabled --drive-folder-id "<ID>" --drive-folder-name "<NAME>"` (and to any active `course_config.json`), and keep local file downloads optional unless they want copies on disk.
3. **Local per-course project folders (secondary storage step, after Drive):**
   - Confirm or note their local `courses_root` (default `~/Documents/Brightspace-Courses`) as the lightweight local folder for per-course Antigravity projects.
   - Briefly explain the two-layer setup: Google Drive holds their main synced library across all courses, while each synced course gets its own small local `<COURSE_CODE>/` folder opened as its own Antigravity project (`File -> Open Folder`) so **Study Sources**, `manifest.json`, `course_config.json`, and `AGENTS.md` stay isolated per course.
4. **Optional Master Notion Semester Hub & Personal Style Reference:**
   Once NotebookLM, Google Drive, and local project expectations are sorted, guide them through the two optional pieces cleanly:
   - Ask if they would like to connect or turn on `/notion-hub` (`antigravity-plugins-partners/plugin/notion`) to build one Master Semester Hub across all courses (built-in **Swamp / Frog Pond** or **Clean Minimal** preset, or adapting a downloaded Marketplace starter) while NotebookLM holds their active course readings.
   - Invite them to drop in a past assignment, rubric, or slide deck for `/build-course-style`, or let them know they can jump straight in using the built-in starter style backed by the 5-area Anti-AI Reference Pack.
5. **If everything is already `Ready`:**
   Confirm everything is connected and ready, remind them to open each course's `<COURSE_CODE>/` folder as its own Antigravity project so **Study Sources** stays isolated, and ask which course they want to sync first (or whether they want to update a saved preference such as `drive_folder_name`, `courses_root`, or `study_style`).
6. **Optional Display Style Choice (Quick 1-Line Preference):**
   Offer the user a quick display style choice saved outside Git: **Default (`cat_compact`)** for the cat banner with colored status dots, **Compact (`minimal`)** for no mascot and tighter output, or **Plain Mode (`plain`)** for ASCII-only `[OK]`/`[!]` markers with no mascot or emoji (ideal for minimal output and legacy terminals). If they choose one, persist it via `python "<plugin>/scripts/course_sync.py" style preset <cat_compact|minimal|plain> --global`.

## Step D: Save Personal Defaults (When Updating Settings)

Whenever the user asks to save or update defaults (`drive_folder_id`, `drive_folder_name`, `courses_root`, `study_style`, Drive or NotebookLM flags), run `course_sync.py profile-init` using only supported flags:

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py profile-init \
  --name "<OPTIONAL_NAME>" \
  --root "<COURSES_ROOT>" \
  --study-style "<balanced|exam_cram|deep_conceptual|flashcards>" \
  [--drive-enabled] \
  [--drive-folder-id "<DRIVE_FOLDER_ID>" --drive-folder-name "<DRIVE_FOLDER_NAME>"] \
  [--notebooklm-enabled --lock-mode strict_notebooklm] \
  [--include-videos]
```

Valid `--study-style` values are `balanced`, `deep_conceptual`, `exam_cram`, and `flashcards`. Valid `--lock-mode` values are `local_only`, `local_and_notebooklm`, and `strict_notebooklm`.
