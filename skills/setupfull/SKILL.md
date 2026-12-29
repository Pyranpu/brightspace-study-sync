---
name: setupfull
description: "[BSS] Full environment, companion-plugin, and course onboarding wizard for Brightspace Study Sync."
argument_hint: "<plugins|course>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write, Edit
---

# Setup Full

Use this skill when the user invokes `/setupfull` with `plugins` or `course` to run full environment installation or course onboarding. For quick connection checks on a lightweight model, use `/setup`.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/` on macOS/Linux, `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\"` on Windows PowerShell (if bare `python` hits the WindowsApps stub, use `py -3` or the `"command"` path inside `<plugin>/mcp_config.json`), or `${CLAUDE_PLUGIN_ROOT}/scripts/` on Claude Code.

**Toggle-On Immediate Install Policy:** Never dump manual install docs on a user when a tool is missing. Instead, group missing items into:
- **Zero-Input Auto-Install:** Tools you can install and configure completely once toggled on (Git, Node.js, `agy-fast`, `Ponytail`, `notebooklm-mcp-cli`, `FxckMcp` clone, desktop Anki binary via `winget`/`brew`). Offer a simple yes/toggle prompt and run the install immediately.
- **Sign-In / UI Click Required:** Items that need one browser sign-in or app UI click (`Usage Monitor` in Plugins Manager, `NotebookLM` `auth_setup`, `Google Drive` OAuth in Plugins Manager, `Tailscale` login + MagicDNS/HTTPS, `Anki` add-on codes in Anki UI). Auto-install every local prerequisite first, then guide only that single user action.

**Strict Agent-Only Guardrail:** Run pre-checks silently before replying. Never print internal branching notes, raw tool names, or parenthetical agent instructions in user-facing output.

**First-Line-Only & Honest Model-Escalation Guardrails:** Tell students to paste any suggested slash command as the **first line of a new chat message**. `/setupfull` orchestrates multi-step installs and workspace scaffolding; if a sub-step needs a heavier reasoning model, tell the user honestly, and once heavy onboarding finishes, remind them to step back down to a fast, lightweight model for routine `/setup` checks and daily chat.

## Plain-English Quick Orientation

- **What is the Study Panel?** Your local course dashboard where you pick which PDFs AI can read, copy pairing codes, build Studio prompts, and inspect Local vs. Drive counts. Open it anytime by asking `"Open the Study Sources panel"` or visiting `http://127.0.0.1:9495`.
- **How to create a NotebookLM notebook (2 ways):**
  1. **Automatic (MCP):** When NotebookLM is signed in, `/setupfull course` or `/course-cloud-sync` creates and links the notebook for you.
  2. **Manual (Browser URL):** Open `notebooklm.google.com` -> click **+ New notebook** -> copy the web address from your browser bar -> open **Study Panel -> Settings** -> paste it into **NotebookLM URL** -> click **Save**.
- **What is Configure Chat?** It tells NotebookLM how to answer and keeps your course rules out of Sources so citations stay clean.
- **Out of AGY usage? Keep studying:** NotebookLM handles heavy reading on its own quota, and optional **FxckMcp** lets Gemini Web read and edit your **exact local study files** just like Antigravity while your AGY usage resets.

**Canonical Naming:** Always use **Cheat Sheet** when referring to condensed module reference sheets.

## Argument Routing

- `/setupfull plugins` -> Run **Flow 1: Plugins & Environment**.
- `/setupfull course` -> Run **Flow 2: Course Onboarding**.
- If no argument is provided, present a clean 2-item plain-English menu and wait for the user's choice:
  1. **Plugins & environment:** Install or verify companion plugins and MCP servers.
  2. **Link a course:** Set up a Brightspace course workspace and storage mode.

---

## Flow 1: `plugins` (Full Environment & Companion Plugins)

> **Plain-English Summary:** You do not need any add-on below to sort Brightspace ZIPs or study with NotebookLM. Only turn on optional helpers you actually want (for example: Anki flashcards or **FxckMcp** so Gemini Web can keep working on your local study files while your AGY usage resets).

1. **Detect OS & Ask What to Toggle On:**
   - Detect OS (Windows PowerShell vs. macOS/Linux) and active runtime (Antigravity Gemini vs. Claude Code).
   - If `.brightspace-sync/plugins_manifest.json` exists in the workspace, read its opt-in flags (`true`/`false` per tool).
   - If `.brightspace-sync/plugins_manifest.json` is absent, do not dump raw tool names and force an immediate choice. First ask how the user wants to proceed, putting this option first as **(Recommended)**:
     1. *(Recommended)* `"Give me more details on the plugins, and how I can use them before I choose?"`
     2. `"I already know which ones I want, let me pick from the list."`
     3. `"Skip optional plugins for now."`
   - If the user picks the recommended option, give a concise, plain-English overview of what each optional tool does and how a student uses it (`Usage Monitor` for tracking AI quota and speed, `Ponytail` for keeping code/script fixes minimal, `nonhuman` as an opt-in execution mode for minimal-diff code/fix steps after `/plan` or `/ponytail`, `agy-fast` for faster workspace file search and edits, `Anki + AnkiConnect` for sending flashcards straight to Anki, `Zotero + zotero-mcp` for managing course/research PDFs and citations, `NotebookLM MCP` for syncing course sources into NotebookLM, `Notion` for building a semester/course hub, `tokrim` (`tkr`, optional no-hook mode) for trimming repetitive terminal, test, and git noise locally so AI coding quotas last longer, and `FxckMcp Local Bridge` for remote access to local study files), then present the toggle list and offer to install any selected missing ones immediately. Note that Antigravity loads `nonhuman` rules globally in every session while enabled, so keep it off or overridden when working on study guides or shared academic deliverables. Never force-install opted-out tools.

2. **Core CLI Prerequisites (Python, Node.js, Git, `uv`):**
   - Check `python --version` (or `py -3 --version` / `python3 --version`), `node --version`, `git --version`, and `uv --version` (when Zotero or NotebookLM MCP is toggled on).
   - If `git`, `node`, or `uv` is missing and needed by a toggled-on tool, offer to install immediately (`winget install --id Git.Git -e --source winget`, `winget install OpenJS.NodeJS.LTS`, `winget install --id=astral-sh.uv -e` on Windows; `brew install git node uv` on macOS; `sudo apt install git nodejs` and `curl -LsSf https://astral.sh/uv/install.sh | sh` on Ubuntu/Debian).

3. **Companion Plugins & MCP Install Reference (Self-Contained):**
   - Check `~/.gemini/config/plugins/{agy-fast,usage-monitor,ponytail}` (or Claude equivalents) and offer to install/repair any missing opted-in item immediately:

| Tool | Detection / Check | Immediate Install / Repair Command |
| :--- | :--- | :--- |
| **`agy-fast`** | `~/.gemini/config/plugins/agy-fast` | `git clone https://github.com/INK-Q/agy-fast.git "$HOME/.gemini/config/plugins/agy-fast"`; if `hooks/hooks.json` conflicts with local policy, back up `hooks.json -> hooks.json.bak`, then reload Antigravity and enable `agy-fast` in Plugins Manager. |
| **`Ponytail`** | `~/.gemini/config/plugins/ponytail` | `git clone https://github.com/DietrichGebert/ponytail.git "$HOME/.gemini/config/plugins/ponytail"` |
| **`nonhuman`** (Opt-in) | `~/.gemini/config/plugins/nonhuman` | `agy plugin install https://github.com/nagisanzenin/nonhuman` |
| **`tokrim`** (`tkr`, Opt-in, No-Hook) | `tkr doctor` (verify `hook: off` and `tkr` on PATH) | Never run `tkr init --hook` on Antigravity. macOS/Linux: `brew install devxdh/tap/tkr` or `curl -fsSL https://raw.githubusercontent.com/devxdh/tokrim/main/install.sh \| bash`, then `tkr init` (no `--hook`). Windows: use the 1-click cloud build and local no-hook installer from `https://github.com/Pyranpu/tokrim.git` (`install-local.ps1 -AddGeminiRule`, UTF-8 no-BOM; never prefix Windows `>` file redirects with `tkr`). |
| **`Usage Monitor`** | `~/.gemini/config/plugins/usage-monitor` | Install/enable **Usage & Speed Monitor** in Antigravity Plugins Manager. |
| **`Anki` + Add-ons** | `%APPDATA%\Anki2\addons21\` (Win) / `~/Library/Application Support/Anki2/addons21/` (macOS) or `127.0.0.1:8765` | Auto-install desktop (`winget install Anki.Anki` / `brew install --cask anki`), then guide one UI step: `Tools -> Add-ons -> Get Add-ons...` with codes `1011095603` (Onigiri) and `2055492159` (AnkiConnect). |
| **`Zotero` + MCP** | Desktop app + `127.0.0.1:23119` + `zotero-mcp` in MCP config | Auto-install desktop (`winget install DigitalScholar.Zotero` / `brew install --cask zotero`) and `uv tool install git+https://github.com/54yyyu/zotero-mcp.git` (plus Better BibTeX / Linter `.xpi` if opted in), then wire `zotero-mcp` into `mcp_config.json`. |
| **`NotebookLM MCP`** | `notebooklm` MCP `server_health` | Auto-install `uv tool install notebooklm-mcp-cli` (or `pip install notebooklm-mcp-cli`), register in `mcp_config.json` (or `~/.claude.json`), then run `auth_setup(show_browser=true)` for one-click browser sign-in. |
| **`Notion`** | `notion` partner plugin or `notion-search` tool | Enable `antigravity-plugins-partners/plugin/notion` in Plugins Manager (or add remote MCP `https://mcp.notion.com/mcp` to `mcp_config.json`). |
| **`FxckMcp` Bridge** | `~/.fxckmcp-app` + `tailscale status` | Offer immediate zero-dep clone (`git clone https://github.com/zackruce/fxckmcp.git "$env:USERPROFILE\.fxckmcp-app"` on PowerShell or `~/.fxckmcp-app` on macOS/Linux) + `tailscale funnel --bg 9494` + `node fxckmcp.js install-autostart "<STUDY_FOLDER>" --funnel` (omitting `--rotate-token`), then verify with `node fxckmcp.js status --port 9494` (see `<plugin>/docs/FXCKMCP_BRIDGE.md`). |

   Copy-ready `mcpServers` entries for `zotero-mcp` and `notebooklm-mcp-cli` (merge into `~/.gemini/antigravity/mcp_config.json` or `~/.claude.json`):
   ```json
   {
     "zotero": {
       "command": "zotero-mcp",
       "env": { "ZOTERO_LOCAL": "true" }
     },
     "notebooklm": {
       "command": "notebooklm-mcp"
     }
   }
   ```

4. **5-Server Workspace MCP Tier 0/1/2 Selector:**
   - Run the 5-server Workspace MCP Tier 0/1/2 detector with the active workspace:
     `python "<plugin>/scripts/mcp_detect.py" --workspace "<active_workspace>"`
   - Present the detected Tier 0, Tier 1, and Tier 2 servers clearly. If Tier 2 (`manual_handoff`) is reported and the user wants automated Drive/Docs/Sheets sync, offer to walk through `<plugin>/docs/USER_GUIDE.md` Section 6 (Upgrade B).

5. **Final Summary, Display Style Choice & Quota Step-Down Reminder:**
   - Run `python "<plugin>/scripts/course_sync.py" setup-check --workspace-dir "<active_workspace>"` and paste its stdout directly as live Markdown in your chat response (NEVER wrap the entire CLI output in an outer code block), then add any `Installed` / `Updated` / `Repaired` / `Skipped` notes.
   - Offer a quick display style choice saved outside Git: **Default** (cat banner + colored status dots), **Compact** (no mascot, tighter output), or **Plain Mode** (ASCII-only `[OK]`/`[!]` markers, no mascot or emoji). Persist any choice silently via `python "<plugin>/scripts/course_sync.py" style preset <cat_compact|minimal|plain> --global` without printing raw CLI commands unless asked.
   - End with a clear **quota step-down reminder**: now that full environment onboarding is complete, switch back to a fast, lightweight model for routine `/setup` checks and everyday study Q&A.

---

## Flow 2: `course` (Course Onboarding & 3-Mode Selector)

> **Plain-English Summary:** This connects one imported course to your preferred storage (local PC or Google Drive + local), builds your course index and NotebookLM instructions, and links your NotebookLM notebook with source rules so AI stays anchored to your professor's files.

0. **Auto-Detect Existing Extension-Synced Course First:**
   - Silently check `courses_root` (via `python "<plugin>/scripts/course_sync.py" status --json` or checking for `course_config.json` and `manifest.json`) to see whether the target course was already auto-initialized by the **Chrome Brightspace Bridge extension**.
   - **If already synced via Chrome extension:** Confirm to the user that their sorted course files were detected, **skip Step 2 (`course_sync.py init`) and Step 3 manual ZIP unzipping**, and jump straight to:
     1. Confirming their storage mode (**Local + Online (Hybrid)** vs. **Local Only (Private PC)**).
     2. Generating `COURSE_INDEX.md` and `notebooklm_custom_instructions.txt` (`report` + `instructions build --summary --copy`).
     3. Linking **NotebookLM** (`notebook_url`, auto-created via MCP or pasted from `notebooklm.google.com` -> `+ New notebook` -> copy URL -> **Study Panel -> Settings -> NotebookLM URL -> Save**) and choosing a source lock level (`level_2_research` or `level_3_locked`).
   - **If not synced yet:** Offer **zero-extension Table of Contents ZIP** (Brightspace -> **Content** -> **Table of Contents** -> **Download**) as the simple first path, and mention the **Chrome Brightspace Bridge** as the optional 1-click path (open **Study Panel** via `"Open the Study Sources panel"` or `http://127.0.0.1:9495` -> **Settings -> Chrome Extension Bridge -> Copy Pair Code**, paste into the extension popup, then click **Sync to BSS** next to **Download**).

1. **Present the 3 Workspace Modes Upfront:**
   Before downloading or organizing any files, present all three modes clearly and wait for the user's choice:
   - **Local + Online (Hybrid)** *(Recommended, `--workflow-mode antigravity_default --storage-mode google_drive`)*:
     - Uses **Google Drive** as your synced cloud library plus a lightweight local `<COURSE_CODE>/` folder, runs bulk ZIP organization in one pass, and is always interruptible with 1-click `.md` handoff prompts.
   - **Local Only (Private PC)** (`--workflow-mode antigravity_default --storage-mode local`):
     - Keeps all course files (`sources/`, `pages/`), Anki decks, Zotero citations, and slide figure extractions strictly offline on your PC with zero cloud uploads.
   - **Online Only (Browser & Drive)** (`--workflow-mode gemini_offload --storage-mode google_drive`):
     - Gated on copying/pasting the organizing prompts from `<plugin>/templates/gemini_skills/` into Gemini Web.
     - **Upfront Warning:** Gemini Web requires a separate confirmation click for every file move, rename, or edit (~200 clicks / ~13 min for a full course), whereas Hybrid/Local Only runs bulk organization in one pass.

2. **Initialize Course Workspace (`course_sync.py init`):**
   - Run `python "<plugin>/scripts/course_sync.py" init --course "<COURSE_CODE>" --title "<TITLE>" --workflow-mode <MODE> --storage-mode <STORAGE>` inside the student's `courses_root`.
   - If **Online Only** (`gemini_offload`) is chosen, give the user the exact prompt from `<plugin>/templates/gemini_skills/` to paste into Gemini Web before running `"I am done, organize it"`.

3. **1-Click Brightspace TOC Full-Course ZIP Local Unzip & Index:**
   - Unpack the downloaded Brightspace Table of Contents `.zip` while checking `< 10 MB` Drive limits:
     `python "<plugin>/scripts/course_sync.py" sync --course-dir "<COURSE_DIR>" --toc-zip-handoff "<PATH_TO_ZIP>"`
   - If `.sync_staging/toc.json` is present, run `python "<plugin>/scripts/course_sync.py" ingest --course-dir "<COURSE_DIR>" --toc "<TOC_JSON>"`; otherwise organize extracted lecture/reading files into `sources/` and HTML pages into `pages/` (skipping `excluded_assessment`).
   - Build `COURSE_INDEX.md` and `notebooklm_custom_instructions.txt`:
     `python "<plugin>/scripts/course_sync.py" report --course-dir "<COURSE_DIR>"`
     `python "<plugin>/scripts/course_sync.py" instructions --course-dir "<COURSE_DIR>" build --summary --copy`

4. **NotebookLM Sync, Configure Chat & Custom Notebook Summary (Skip for Local Only):**
   - If no notebook is linked yet, create one **automatically** (when signed in via NotebookLM MCP) or **manually** (`notebooklm.google.com` -> **+ New notebook** -> copy URL -> paste into **Study Panel -> Settings -> NotebookLM URL -> Save**).
   - Upload only primary course files (`sources/` and `pages/`, excluding `sources/03-Discovery-Reports/` and internal config files) to NotebookLM Sources.
   - Apply course rules in **Configure Chat > Custom** (`<= 9,500` chars) so NotebookLM knows how to answer while keeping rules out of Sources and citations clean. Clear stale chat history if sources changed, and then update the **Custom Notebook Summary** via the **Customize** modal **after Configure Chat** is saved.

## What to do next

Tell the student to paste the command they want as the first line of a new chat message:
- **After `/setupfull plugins`:** Paste `/setupfull course` to link your first course (or `/features` to see what each add-on gives you).
- **After `/setupfull course`:** Paste `/course-cloud-sync` to upload new files, or `/notebook-studio flashcards` to generate flashcards on NotebookLM's separate quota.
- **Need to keep studying while AGY usage resets?** Use NotebookLM on its separate quota, or use optional FxckMcp so Gemini Web reads and edits your local study files directly.
