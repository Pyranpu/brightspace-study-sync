# Brightspace Study Sync for Claude Code & Claude Desktop

Brightspace Study Sync (`v0.8.4`) gives Claude Code and Claude Desktop users the full ultra-lean coursework core: the **Standalone Browser Study Panel** (`http://127.0.0.1:9495`), the optional **Chrome Brightspace Bridge (MV3)** extension, deterministic safety hooks, and direct local file access with zero upfront project-folder requirement.

## What Works in Claude Code & Claude Desktop

- **Standalone Browser Study Panel (`http://127.0.0.1:9495`):** Visual local course dashboard launched via `start-study-panel.ps1` / `start-study-panel.sh` (or `python scripts/study_panel_mcp.py --serve --open`). Drop Brightspace `.zip` exports, toggle active primary sources, configure NotebookLM URLs, build Queue Studio prompts, and verify grounding thresholds.
- **Chrome Brightspace Bridge (MV3, optional):** Unpacked extension at `extensions/chrome-brightspace-bridge/chrome-extension` pairs directly with the Study Panel on `127.0.0.1:9495` for 1-click sorted downloads, inside-file slide title extraction, companion grouping (`L03-1`), SHA-256 deduplication, and quiz/LTI blocking.
- **Direct Local File Access (Downloads-First):** Starts straight from `~/Downloads` (or any folder you choose via `BRIGHTSPACE_COURSES_ROOT` or `profile.json`). No upfront `Documents/Brightspace-Courses` directory is required.
- **Deterministic Safety Hooks:** Blocks graded quizzes, exams, surveys, and external homework portals (Gradescope, Crowdmark, Mobius, WeBWorK, Pearson, McGraw-Hill, Wiley) and protects course source isolation via `PreToolUse`, `PostToolUse`, and `Stop` hooks.
- **Local Coursework CLI & Skills:** Run `/course-init`, `/course-ingest`, `/course-qa`, `/course-sources`, plus shared coursework skills (`/setup`, `/setupfull`, `/brightspace-sync`, `/course-cloud-sync`, `/study-sets`, `/notebook-studio`, `/interactive-excel-walkthrough`, `/features`).

## Install & Quick Start

### Option 1: PowerShell / Terminal Installer (Recommended)

**Windows (PowerShell):**

```powershell
$env:BRIGHTSPACE_INSTALL_TARGET = "claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux:**

```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target claude
```

*(Use `"both"` / `--target both` to install for both Antigravity and Claude Code.)*

### Option 2: Native Claude Code Marketplace Commands

```text
/plugin marketplace add Pyranpu/brightspace-study-sync
/plugin install brightspace-study-sync@brightspace-study-sync
```

### First 3 Steps After Installing

1. **Optional visual dashboard:** Run `start-study-panel.ps1 -Open` (Windows) or `start-study-panel.sh --open` (macOS/Linux) inside `~/.claude/brightspace-study-sync` to open `http://127.0.0.1:9495`.
2. **Optional Chrome Brightspace Bridge:** Open `chrome://extensions` -> enable **Developer mode** -> **Load unpacked** -> select `~/.claude/brightspace-study-sync/extensions/chrome-brightspace-bridge/chrome-extension`, then copy the Pair Code from **Study Panel -> Settings**.
3. **Initialize & study with Claude:** Run `claude` (no project folder required), then run `/course-init` or drop a Brightspace Table of Contents `.zip` into `/course-ingest`. Use `/course-sources` and `/course-qa` for local source management and grounded Q&A.

---

<details>
<summary>Technical Reference (Hooks, CLI Tools & Available Skills)</summary>

### Lifecycle Hooks (`hooks/hooks.json` -> `scripts/claude_hooks.py`)
- `SessionStart`: detects `<COURSE_CODE>/` workspace, active strictness level, and active source counts.
- `UserPromptSubmit`: injects active strictness and Hard-Stop Brick reminders into `additionalContext`.
- `PreToolUse` (`onFailure: "block"`, exit code 2): blocks Brightspace quiz/exam/survey and graded LTI URLs, blocks `source_add` on forbidden paths, blocks `WebSearch`/`WebFetch` under `level_3_locked` without `provenance_loss_confirmed`, and guards unconfirmed paid API calls or `.sync_staging/gemini_handoff/`.
- `PostToolUse`: warns on indirect prompt-injection patterns and HTML SSO login redirects.
- `Stop`: reminds when a deliverable violates active Level 2/3 source-grounding rules.

### Shared Coursework CLI Tools (`v0.8.4`)
- `course_sync.py` (`init`, `sync`, `ingest`, `screen-toc`, `strictness`, `sources`, `instructions`, `status`, `report`, `studio`, `anki`, `style`, `setup-check`, `extensions`)
- `study_panel_mcp.py` (`--serve`, `--open`, `--courses-root`, stdio MCP mode)
- `anki_sync.py` (`export`, `lint`, `push`, `occlude`)
- `compile_study_guide.py`, `pdf_slide_indexer.py`, `diff_docx.py`, `extension_registry.py`, `mcp_detect.py`, `ui_style.py`

### Available Skills
- **Claude Workflow Skills (`extensions/claude-code/skills/`):** `/course-init`, `/course-ingest`, `/course-qa`, `/course-sources`
- **Shared Coursework Skills (`skills/`):** `/setup`, `/setupfull`, `/features`, `/brightspace-sync`, `/course-cloud-sync`, `/study-sets`, `/notebook-studio`, `/interactive-excel-walkthrough`

### Local Clone Validation
```bash
claude plugin validate /path/to/brightspace-study-sync --strict --json
claude --plugin-dir /path/to/brightspace-study-sync
```

</details>
