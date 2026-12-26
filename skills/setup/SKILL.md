---
name: setup
description: Guided setup and live connection check for your study workspace; checks NotebookLM, Google Drive, Zotero, Notion, companion plugins, Claude MCP configs, and Style Reference.
argument_hint: "[optional checks]"
allowed_tools: Bash, Read
---

# Setup

Use this skill when the user invokes `/setup` or asks to verify, fix, or configure their study workflow.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py` on Antigravity (or `${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py` / `~/.claude/brightspace-study-sync/scripts/course_sync.py` on Claude Code). On Windows PowerShell, if bare `python` hits the Store stub, use `py -3` or the `"command"` path inside `<plugin>/mcp_config.json`.

**Immediate Offer-to-Install Rule:** Whenever a required or optional piece (`NotebookLM MCP`, `Google Drive`, companion plugins, etc.) is missing, **offer to install and configure it immediately** rather than handing the user manual setup steps. For zero-input packages/plugins, let the user toggle them on with a simple yes and run the install automatically; for browser-auth items (`auth_setup`, Google Drive OAuth), install any local prerequisite first and guide only the single sign-in click.

**Strict Agent-Only Guardrail:** Everything inside Step A, Step C branching logic, and tool call notes is strictly internal to the agent. NEVER print internal instructions, tool names, conditional hints, or parenthetical branching notes (such as `(If no, launch...)`, `(Start syncing...)`, or `(Only suggest Anki if...)`) in your reply to the user. Run all checks silently first, then write a warm, clear, student-friendly response.

**First-Line-Only & Honest Model-Escalation Guardrails:** Keep `/setup` lightweight (designed to run on lightweight/fast models). Detect Gemini vs. Claude statefully without asking survey questions, run Drive and NotebookLM pre-checks silently, and propose the default Drive study root cleanly. Tell students to paste any suggested slash command as the **first line of a new chat message** (never say "on Line 1"). When a task needs heavy environment installation, full course bulk onboarding, or multi-stage research-paper setup, honestly recommend `/setupfull` or a higher-tier model rather than straining a lightweight session.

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
   - On Antigravity, call `list_plugin_accounts` to check if `gdrive` is signed in (skip `list_plugin_accounts` on Claude Code and check `~/.claude.json` / `./.mcp.json` instead).
   - Run `python "<plugin>/scripts/course_sync.py" profile-show` (using the platform path above) to inspect `courses_root`, `study_style`, `default_google_drive_enabled`, `drive_folder_id`, `drive_folder_name`, `default_notebooklm_enabled`, and `default_lock_mode`.
   - Check the active workspace or `courses_root` for any existing `course_config.json` with a linked `root_folder_id` / `drive_folder_id` or `drive_folder_name`.
   - Check for any existing Style Card (`style-guides/*.md` in the course workspace or `~/.gemini/config/plugins/match-my-writing-style`), and confirm `skills/build-course-style/references/default-starter-style.md` is ready as the built-in fallback.

## Step B: Crisp Live Status Snapshot & Minimal Menu

Run `python "<plugin>/scripts/course_sync.py" setup-check --workspace-dir "<active_workspace>"` first and paste its stdout directly as live Markdown in your chat response (NEVER wrap the entire CLI output in an outer code block, and do not rewrite or reformat the table prose). The built-in text mascot is self-contained inside `ui_style.py` and does not require any external Atom plugin.

Present a warm, readable, minimal menu-first response built from the real Step A findings. Keep raw folder paths, MCP config paths, companion plugin install URLs, and CLI flags hidden behind explicit user requests or `/setupfull` instead of printing them up front on first-time onboarding. Include these parts in order, keeping every line natural and free of developer jargon:

1. **What would you like to do next?** (show a brief, uncluttered 3-choice plain-English menu right after the status snapshot, putting the zero-extension, zero-sign-in first win first):
   - **Import your first Brightspace course (works right now, zero extensions or extra sign-ins):** Open Brightspace -> **Content** -> **Table of Contents** -> click **Download**, then drop the ZIP or paste its path here. *(Optional faster method if you installed the **Chrome Brightspace Bridge** extension: click **Sync to BSS** right next to **Download**.)* After importing, paste `/setupfull course` as the first line of a new chat message to link NotebookLM and pick your source rules.
   - **Connect cloud study tools (optional 1-click upgrades):** Connect NotebookLM or Google Drive, one step at a time.
   - **Tour features or choose display style:** Paste `/features` for a quick tour of everything this plugin can do, or switch between **Default** (cat banner and colored status dots), **Compact** (no mascot, tighter output), or **Plain Mode** (ASCII-only `[OK]`/`[!]` markers, saved outside Git).
2. **Quick Plain-English Orientation (3 short bullets, only when helpful on first run):**
   - **What is the Study Panel?** Your local course dashboard to pick which PDFs AI can read, copy pairing codes, build Studio prompts, and check style or grounding status. Open it anytime by asking `"Open the Study Sources panel"` or visiting `http://127.0.0.1:9495`.
   - **Create a NotebookLM notebook (2 ways):** **Automatic** via `/setupfull course` when NotebookLM is signed in, or **Manual**: open `notebooklm.google.com` -> click **+ New notebook** -> copy the browser URL -> open **Study Panel -> Settings** -> paste it into **NotebookLM URL** -> click **Save**.
   - **What is Configure Chat?** It tells NotebookLM how to answer and keeps your course rules out of Sources so citation chips stay clean.
3. **Brief Connection Notes (Only What Needs Attention):**
   - Summarize only the items from Step A that actually need action (`NotebookLM`, `Google Drive`, `Style Reference`, or optional `Notion Master Semester Hub`), reminding the student that local course import works immediately even before connecting cloud tools.
   - Only share technical details (such as `notebooklm-mcp-cli`, `54yyyu/zotero-mcp`, `~/.claude.json` / `./.mcp.json` paths, companion plugin GitHub links for `usage-monitor`, `agy-fast`, or `ponytail`, or local `<COURSE_CODE>/` folder paths) when the user explicitly asks for them, runs `/setupfull`, or is on Claude Code.
4. **Quota & Context Tip (2 short lines max, tailored to the detected runtime):**
   - **If Gemini on a Google plan is detected:** NotebookLM handles heavy course reading on its own quota while Antigravity manages your workspace; start a **new chat** or run `/compact` when context fills up.
   - **If Claude is detected:** Claude handles local course workspaces and study outputs; `/gemini-refine` packages feedback locally for Gemini web, and starting a fresh chat or running `/compact` keeps sessions lean.
5. **What to do next (Always End With Copy-Ready Commands):**
   Show these exact commands and tell the student to paste the one they want as the first line of a new chat message:
   - `/features` (quick tour of everything this plugin can do)
   - `/setupfull course` (link an imported course, connect NotebookLM, and pick source lock rules)
   - `/brightspace-sync` (import and screen a Brightspace course)
   - `/setup` (re-check live connections anytime)

**Agent Rule for Flashcards & Anki (Never Print as a Rule):**
- Route flashcards to **NotebookLM** (`/notebook-studio`) by default.
- Only casually suggest Anki (`/study-sets`) in three cases: (a) the user hits trouble syncing NotebookLM and still wants flashcards, (b) the user is detected on **Claude**, or (c) the user explicitly asks for an Anki deck.

**Do NOT include** any "Built-In Research Foundation" or "Source Grounding" blocks in `/setup` output (those live in `README.md`).

## Step C: Guided One-Step-at-a-Time Setup (Never a Multi-Question Survey)

Only guide the user through what they picked or what still needs attention from Step A. Handle **one clear step at a time**, waiting for their reply before moving to the next item:

1. **If the user chooses to import a Brightspace course right away (First Win before OAuth):**
   - Do not block them on NotebookLM or Google Drive sign-ins. If they already synced via the **Chrome Brightspace Bridge extension**, detect the initialized folder and skip straight to offering `/setupfull course` for NotebookLM linking and source locking. Otherwise ask for their downloaded Brightspace Table of Contents ZIP path (or course code + title) and run local course initialization + ZIP extraction immediately (`course_sync.py init` + `sync --toc-zip-handoff` + `report` + `instructions build --summary --copy`), then celebrate the organized folder and offer `/setupfull course` to connect NotebookLM or Google Drive next.
2. **If connecting NotebookLM (optional cloud upgrade):**
   - If the `notebooklm` MCP server is not installed/registered yet, offer to install `notebooklm-mcp-cli` immediately (`uv tool install notebooklm-mcp-cli` or `pip install notebooklm-mcp-cli`) and add its server entry (`~/.gemini/antigravity/mcp_config.json` on Antigravity, or `~/.claude.json` / `./.mcp.json` on Claude Code) once the user confirms.
   - Once `notebooklm` MCP is reachable, offer to open sign-in right now, call `auth_setup(show_browser=true)` when they say yes, and re-check `server_health` after they finish signing in.
3. **If connecting Google Drive (root study folder):**
   - If `gdrive` is not signed in yet (on Antigravity), ask the student to connect Google Drive in **Customizations / Plugins** (or offer to run `/setupfull plugins` / Workspace MCP setup) and continue once connected. On Claude Code, check or configure `gws-drive` in `~/.claude.json` / `./.mcp.json`.
   - If `gdrive` is signed in but no root study folder (`drive_folder_id`) is saved in their profile yet, make dedicating a root **Google Drive** study folder (for example, `Brightspace Study Hub`) the primary cloud storage step for all courses. Ask whether they want it created at the top of Drive or inside an existing folder. Once confirmed, create it with `gdrive mutate mkdir`, save it to their profile via `course_sync.py profile-init --drive-enabled --drive-folder-id "<ID>" --drive-folder-name "<NAME>"` (and to any active `course_config.json`), and keep local file downloads optional unless they want copies on disk.
4. **Local course folder (optional dedicated folder):**
   - Start straight from `~/Downloads` (default, zero upfront folder setup). Tell the user they can optionally create a dedicated `Brightspace-Courses` folder at any custom path or drive only if they want one, and save that preference via `course_sync.py profile-init --root "<CUSTOM_PATH>"`.
   - Briefly explain the two-layer setup: Google Drive holds their synced cloud library across all courses (when enabled), while each synced course gets its own small local `<COURSE_CODE>/` folder that can optionally be opened as its own Antigravity project (**Create New Project -> Add Folder**) so **Study Sources**, `manifest.json`, `course_config.json`, and `AGENTS.md` stay isolated per course.
5. **Optional Master Notion Semester Hub & Personal Style Reference:**
   Once their first course or cloud connectors are sorted, guide them through optional pieces cleanly:
   - Ask if they would like to connect or turn on `/notion-hub` (`antigravity-plugins-partners/plugin/notion`) to build one Master Semester Hub across all courses while NotebookLM holds their active course readings.
   - Invite them to drop in a past assignment, rubric, or slide deck for `/build-course-style`, or let them know they can jump straight in using the built-in starter style backed by the 5-area Anti-AI Reference Pack.
6. **If everything is already `Ready`:**
   Confirm everything is connected and ready, remind them to open each course's `<COURSE_CODE>/` folder as its own Antigravity project (**Create New Project -> Add Folder**) so **Study Sources** stays isolated, and ask which course they want to sync first (or whether they want to update a saved preference such as `drive_folder_name`, `courses_root`, or `study_style`).
7. **Optional Display Style Choice (Quick 1-Line Preference):**
   Offer the user a quick display style choice saved outside Git: **Default** (cat banner with colored status dots), **Compact** (no mascot and tighter output), or **Plain Mode** (ASCII-only `[OK]`/`[!]` markers with no mascot or emoji). When they choose one, persist it silently in the background via `python "<plugin>/scripts/course_sync.py" style preset <cat_compact|minimal|plain> --global` without printing raw CLI flags unless asked.

## Step D: Save Personal Defaults (When Updating Settings)

Whenever the user asks to save or update defaults (`drive_folder_id`, `drive_folder_name`, `courses_root`, `study_style`, Drive or NotebookLM flags), run `course_sync.py profile-init` using only supported flags:

```bash
python "<plugin>/scripts/course_sync.py" profile-init \
  --name "<OPTIONAL_NAME>" \
  --root "<COURSES_ROOT>" \
  --study-style "<balanced|exam_cram|deep_conceptual|flashcards>" \
  [--drive-enabled] \
  [--drive-folder-id "<DRIVE_FOLDER_ID>" --drive-folder-name "<DRIVE_FOLDER_NAME>"] \
  [--notebooklm-enabled --lock-mode strict_notebooklm] \
  [--include-videos]
```

Valid `--study-style` values are `balanced`, `deep_conceptual`, `exam_cram`, and `flashcards`. Valid `--lock-mode` values are `local_only`, `local_and_notebooklm`, and `strict_notebooklm`.
