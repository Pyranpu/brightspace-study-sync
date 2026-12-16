---
name: setupfull
description: Full environment, companion-plugin, course, and research-paper onboarding wizard for Brightspace Study Sync.
argument_hint: "<plugins|course|paper>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write, Edit
---

# Setup Full

Use this skill when the user invokes `/setupfull` with `plugins`, `course`, or `paper` to run full environment installation, course onboarding, or research-paper scaffolding. For quick connection checks on a lightweight model, use `/setup`.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\"` on Windows PowerShell.

**Strict Agent-Only Guardrail:** Run pre-checks silently before replying. Never print internal branching notes, raw tool names, or parenthetical agent instructions in user-facing output.

**Line-1-Only & Honest Model-Escalation Guardrails:** Keep any bare prompt/trigger handoffs on Line 1 only. `/setupfull` orchestrates multi-step installs and workspace scaffolding; if a sub-step needs a heavier reasoning model, tell the user honestly, and once heavy onboarding finishes, remind them to step back down to a lightweight model (such as Neon Low) for routine `/setup` checks and daily chat.

**Canonical Naming:** Always use **Cheat Sheet** when referring to condensed module reference sheets.

## Argument Routing

- `/setupfull plugins` -> Run **Flow 1: Plugins & Environment**.
- `/setupfull course` -> Run **Flow 2: Course Onboarding**.
- `/setupfull paper` -> Run **Flow 3: Research Paper Onboarding**.
- If no argument is provided, present a clean 3-item plain-English menu and wait for the user's choice:
  1. **Plugins & environment:** Install or verify companion plugins and MCP servers.
  2. **Link a course:** Set up a Brightspace course workspace and storage mode.
  3. **Research paper:** Scaffold a multi-stage literature review workspace.

---

## Flow 1: `plugins` (Full Environment & Companion Plugins)

1. **Read Opt-In Manifest & Detect OS:**
   - Read `.brightspace-sync/plugins_manifest.json` in the active workspace (or user config) to see which optional components the user opted into. Never force-install opted-out tools.
   - Detect OS (Windows PowerShell vs. macOS/Linux) and active runtime (Antigravity Gemini vs. Claude).

2. **Core CLI Prerequisites (Python, Node.js, Git):**
   - Check `python --version` (or `python3 --version`), `node --version`, and `git --version`.
   - On Windows, if `git` is missing, install or offer:
     `winget install --id Git.Git -e --source winget`

3. **`agy-fast` Hook Safety & Auto-Update Policy:**
   - Check `~/.gemini/config/plugins/agy-fast`.
   - Automatically apply hook safety by backing up `hooks.json` to `hooks.json.bak` (`hooks.json -> hooks.json.bak`) if an active `hooks.json` conflicts with the safe local policy, and ensure `--auto-update notify` is configured.

4. **Companion Plugins Check:**
   - Check installation status of **Usage Monitor** (`~/.gemini/config/plugins/usage-monitor`), **Ponytail** (`~/.gemini/config/plugins/ponytail`), and **Atom** (`~/.gemini/config/plugins/atom`).
   - Record each as `Ready`, `Updated`, `Repaired`, or `Skipped` (if not opted in).

5. **Anki & Add-Ons Check:**
   - Check whether **Anki** is installed locally and whether the required add-ons are present:
     - **Onigiri** (`1011095603`)
     - **AnkiConnect** (`2055492159`)
   - If Anki is opted in and add-ons are missing, provide exact install codes (`1011095603`, `2055492159`) or mark `Skipped` if Anki is not opted in.

6. **Zotero & Bibliography Hygiene Check:**
   - Check whether **Zotero** is installed along with **Better BibTeX** and **Linter** (`zotero-format-metadata` / `ZoteroCiteLinker`) plus `54yyyu/zotero-mcp`.

7. **NotebookLM & Notion Remote MCP:**
   - Check **`notebooklm-mcp-cli`** availability and authentication (`server_health`).
   - Check **Notion remote MCP** (`https://mcp.notion.com/mcp`) configuration and availability.

8. **Chrome Extensions & Paper Fetch Check:**
   - Verify required **Chrome extensions** (Brightspace/Zotero/browser helpers) by running:
     `python "<plugin>/scripts/paper_fetch.py" --check-extensions`

9. **5-Server Workspace MCP Tier 0/1/2 Selector:**
   - Run the 5-server Workspace MCP Tier 0/1/2 detector:
     `python "<plugin>/scripts/mcp_detect.py"`
   - Present the detected Tier 0, Tier 1, and Tier 2 servers clearly.

10. **Optional FxckMcp Local Bridge Check (Opt-In Only):**
    - Only if the user explicitly opts in to `fxckmcp` (never force-installed), verify Node.js 18+, Tailscale Funnel (`tailscale funnel status`), and the local loopback health endpoint on port `9494` (`127.0.0.1:9494`).
    - Point them to `docs/FXCKMCP_BRIDGE.md` for the 24/7 headless setup (always omitting `--rotate-token` and jailing strictly to their study/project folder).

11. **Final Summary, Display Style Choice & Quota Step-Down Reminder:**
    - Run `python "<plugin>/scripts/course_sync.py" setup-check --workspace-dir "<active_workspace>"` and paste its stdout directly as live Markdown in your chat response (NEVER wrap the entire CLI output in an outer code block; the built-in text mascot is independent of the optional external Atom companion plugin), then add any install-specific `Updated` / `Repaired` / `Skipped` notes.
    - Offer a quick display style choice saved outside Git: **Default** (cat banner + colored status dots), **Compact** (no mascot, tighter output), or **Plain Mode** (ASCII-only `[OK]`/`[!]` markers, no mascot or emoji). Persist any choice silently via `python "<plugin>/scripts/course_sync.py" style preset <cat_compact|minimal|plain> --global` without printing raw CLI commands unless asked.
    - End with a clear **quota step-down reminder**: now that full environment onboarding is complete, switch back to a lightweight model (such as Neon Low) for routine `/setup` checks and everyday study Q&A.

---

## Flow 2: `course` (Course Onboarding & Quota Selector)

1. **Present the Two-Option Quota Selector Upfront:**
   Before downloading or organizing any files, present both options clearly and wait for the user's choice:
   - **Option 1 (`antigravity_default`) [Recommended for first-time users]:**
     - Uses **Google Drive (5 TB default)** as the primary synced library across courses, with local storage optional only under Option 1.
     - Always interruptible with 1-click copy `.md` handoff prompts if you want to pause or resume in another session.
     - Runs bulk file organization automatically in one pass.
   - **Option 2 (`gemini_offload`):**
     - Gated on installing `templates/gemini_skills/` into your Gemini workspace.
     - **Upfront Warning:** Gemini Web requires a separate confirmation click for every file move, rename, or edit. That takes roughly **200 clicks** at **~0.25 clicks/sec** (about **13 minutes** of waiting and clicking even with an autoclicker), whereas Option 1 runs bulk organization automatically in one pass.

2. **Initialize Course Workspace & Storage Mode:**
   - If Option 1 (`antigravity_default`) is chosen, configure `course_config.json` / `profile-init` with Google Drive enabled as the primary store (and ask whether to keep optional local copies on disk).
   - If Option 2 (`gemini_offload`) is chosen, verify `templates/gemini_skills/` is installed first before proceeding.

3. **1-Click Brightspace TOC Full-Course ZIP Local Unzip (`--toc-zip-handoff`):**
   - If the student downloaded a full-course Table of Contents `.zip` from Brightspace, run the local unzip handoff (`--toc-zip-handoff`) to unpack modules cleanly while keeping individual files **`< 10 MB`** so Google Drive uploads stay reliable without chunking failures.

4. **NotebookLM Sync, Configure Chat & Custom Notebook Summary:**
   - Upload only primary course files (`sources/` and `pages/`, excluding `sources/03-Discovery-Reports/` and internal config files) to NotebookLM Sources.
   - Apply course rules in **Configure Chat > Custom** (up to 9,500 chars), clear stale chat history if sources changed, and then update the **Custom Notebook Summary** via the **Customize** modal **after Configure Chat** is saved.

---

## Flow 3: `paper` (Multi-Stage Research Paper Onboarding)

1. **Scaffold Research Workspace & Set L2/L3 Lock:**
   - Scaffold the paper workspace directories (`sources/`, `sources/03-Discovery-Reports/`, `.sync_staging/gemini_handoff/`, `deliverables/`, `style-guides/`).
   - Set the strict citation lock mode to **`level_2_research`** or **`level_3_locked`** in `course_config.json` (and `profile-init --lock-mode strict_notebooklm` when NotebookLM is enabled) so no deliverable can cite unverified or missing full-text papers.

2. **Stage 1: Scopus Discovery (Boolean Query & Top-20 Export):**
   - Guide the user to run a **Scopus Advanced Boolean query** for their research topic.
   - Instruct them to sort results by **Date (newest)** first, then **Cited by (highest)**, and export the **top 20 abstracts as a PDF** into `sources/03-Discovery-Reports/`.

3. **Stage 2: Gemini Screening (`screened_papers.json`):**
   - Guide screening of the exported top-20 abstracts PDF using Gemini (or `/gemini-refine` handoff) to produce structured screening decisions saved at:
     `.sync_staging/gemini_handoff/screened_papers.json`

4. **Stage 3: Gate 2 Validation & Full-Text PDF Retrieval (`paper_fetch.py`):**
   - Run `python "<plugin>/scripts/paper_fetch.py"` against `.sync_staging/gemini_handoff/screened_papers.json` to perform **Gate 2 validation** and retrieve verified open-access or institutional full-text PDFs into `sources/` (never shadow libraries).

5. **Stage 4: Google Drive & NotebookLM Upload:**
   - Upload verified primary full-text PDFs from `sources/` to **Google Drive** and **NotebookLM** Sources.
   - Keep `sources/03-Discovery-Reports/` and `.sync_staging/` strictly quarantined out of NotebookLM Sources so citation chips stay clean and academic.
