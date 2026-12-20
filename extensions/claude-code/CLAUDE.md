# Brightspace Study Sync for Claude Code

Brightspace Study Sync is built primarily for **Google Antigravity** (paired with free NotebookLM, Google Drive, and Gemini Web). The Claude Code integration is a **very limited terminal adapter**: it gives you the local file-organizing scripts, safety hooks, and CLI skills, but skips the visual workspace and Google-native study flow.

## What This Plugin Is (and Isn't) with Claude Code

### What works in Claude Code
- **Local course unpacking and sorting:** Unpacks a Brightspace Course Download (`.zip`) into clean folders while stripping out graded quizzes and external homework portals (`/course-init`, `/course-ingest`, `course_sync.py`).
- **Deterministic safety hooks:** Blocks graded LTI/quiz URLs (Gradescope, Crowdmark, Mobius, WeBWorK, Pearson, McGraw-Hill, Wiley) and enforces source-grounding rules on local course folders via `PreToolUse`, `PostToolUse`, and `Stop` hooks.
- **Local study scripts:** Runs the shared Python 3.10+ CLI tools for cheat sheet scaffolding, Anki flashcard/image occlusion export (`anki_sync.py`), methodology/AI disclosure logs (`methodology_log.py`), and local MCP config detection (`~/.claude.json` or `./.mcp.json`).

### What you do NOT get in Claude Code
- **No visual study workspace or dashboard:** Everything stays in the terminal. You do not get Antigravity's visual workspace, remote phone prompting, or the Standalone Browser Dashboard flow out of the box.
- **No built-in free daily study loop:** Antigravity lets you keep heavy setup and daily studying on free Google tiers (NotebookLM + Gemini Web). Running study sessions in Claude Code counts against your Claude plan or API usage.
- **Manual external wiring:** Connecting NotebookLM, Google Drive, or Zotero requires configuring external MCP servers by hand instead of one-click `/setup` flows.

*Want the full experience (free tier, visual study environment, and built-in NotebookLM + Google Drive setup)? Use the main [Setup Guide](../../docs/SETUP_GUIDE.md) for Google Antigravity or Standalone Browser Mode instead.*

---

## If You Still Want to Proceed

You can either ask your Claude Code session to install the plugin for you, or start by running the PowerShell installer below.

### Option 1: Ask Claude Code to Install It

Paste this into an active Claude Code session:

```text
Install the Brightspace Study Sync plugin from https://github.com/Pyranpu/brightspace-study-sync and help me initialize my first course folder.
```

Or run the native plugin commands directly inside Claude Code:

```text
/plugin marketplace add Pyranpu/brightspace-study-sync
/plugin install brightspace-study-sync@brightspace-study-sync
```

### Option 2: Start by Running This in PowerShell

**Windows (PowerShell):** *(Press the Windows key, type `PowerShell`, press Enter, right-click to paste, and press Enter.)*

```powershell
$env:BRIGHTSPACE_INSTALL_TARGET = "claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

*(Use `"both"` instead of `"claude"` to install for both Antigravity and Claude Code. On macOS / Linux, run `curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target claude`.)*

### Quick Start After Installing

1. Run `/course-init` (or `course_sync.py init`) in your course folder to scaffold workspace rules.
2. Run `/course-ingest` (or `course_sync.py sync --course-dir . --toc-zip-handoff <path-to-zip>`) with your Brightspace Course Download (`.zip`).
3. Use `/course-sources` and `/course-qa` to manage active sources and study locally.

---

<details>
<summary>Technical Reference (Hooks, CLI Tools & Available Skills)</summary>

### Lifecycle Hooks (`hooks/hooks.json` -> `scripts/run_hook.sh` -> `scripts/claude_hooks.py`)
- `SessionStart`: detects `<COURSE_CODE>/` workspace, active strictness level, and active source counts.
- `UserPromptSubmit`: injects active strictness and Hard-Stop Brick reminders into `additionalContext`.
- `PreToolUse` (`onFailure: "block"`, exit code 2): blocks Brightspace quiz/exam/survey and graded LTI URLs, blocks `source_add` on forbidden paths, blocks `WebSearch`/`WebFetch` under `level_3_locked` without `provenance_loss_confirmed`, blocks unconfirmed paid deep-research API calls or API key writes, and guards `.sync_staging/gemini_handoff/`.
- `PostToolUse`: warns on indirect prompt-injection patterns and HTML SSO login redirects.
- `Stop`: reminds when a deliverable violates active Level 2/3 source-grounding rules.

### Shared CLI Tools (`v0.7.2`)
- `course_sync.py` (`init`, `sync`, `strictness`, `sources`, `instructions`, `deep-research`, `style`)
- `anki_sync.py` (`export`, `lint`, `push`, `occlude`)
- `paper_fetch.py --check-extensions`
- `methodology_log.py`
- `mcp_detect.py`
- `pipeline_sync.py`
- `diff_docx.py`, `check_docx_visual_qa.py`, `gemini_refine.py`

### Available Skills
- **Claude Workflow Skills (`extensions/claude-code/skills/`):** `/course-init`, `/course-ingest`, `/course-qa`, `/course-sources`
- **Shared Skills (`skills/`):** `/setup`, `/brightspace-sync`, `/course-cloud-sync`, `/build-course-style`, `/study-sets`, `/notebook-studio`, `/notion-hub`, `/gemini-refine`, `/pipeline-sync`

### Local Clone Validation
```bash
claude plugin validate /path/to/brightspace-study-sync --strict --json
claude --plugin-dir /path/to/brightspace-study-sync
```

</details>
