# Claude Code Adapter for Brightspace Study Sync (`v0.7.2`)

Run **Brightspace Study Sync** directly inside **Claude Code** as a native Claude Code plugin (`.claude-plugin/plugin.json`, `hooks/hooks.json`, unified root `skills/`, plus 4 Claude-native workflow skills in `extensions/claude-code/skills/`) or via the standalone installer (`--target claude` or `--target both`). Both platforms share one Python 3.10+ stdlib core (`course_sync.py`, `strictness.py`, `instructions_builder.py`, `research_pipeline.py`, `claude_hooks.py`, `diff_docx.py`, `gemini_refine.py`, `pipeline_sync.py`) with `v0.7.2` parity across Antigravity and Claude Code: Flagship Cheat Sheet generation (`(FS Pg. X)` + `[MEM]` tags, zero duplicated equations, Print-Ready 2-Page Landscape vs. Standalone vs. Digital-Only Portrait layouts, plus `check_docx_visual_qa.py`) and Anki + Image Occlusion support (`anki_sync.py`).

If you are new to Claude Code, you can use this guide to try the workflow in Claude Code first before moving over to **Antigravity**, where you get the visual study environment and can leave your PC on at home to prompt it remotely from a phone browser tab. Because both share the same core and workspace layout, switching later keeps your course setup intact.

### Quick Start Walkthrough (First-Time Users)

1. **Install:** Pick **Option A** inside an active `claude` session or **Option B** in your terminal (`--target claude`) below.
2. **Initialize a course:** Run `/course-init` or `course_sync.py init` to scaffold your course workspace and rules.
3. **Sync & study:** Run `/course-ingest` to pull course materials while skipping graded portals, then study and manage sources with `/course-qa` and `/course-sources`.

## 1. Install on a Fresh Machine

### Option A: Native Claude Code Marketplace Plugin (Recommended)

Inside an active `claude` session:

```text
/plugin marketplace add Pyranpu/brightspace-study-sync
/plugin install brightspace-study-sync@brightspace-study-sync
```

Or validate and load a local clone directly:

```bash
claude plugin validate /path/to/brightspace-study-sync --strict --json
claude --plugin-dir /path/to/brightspace-study-sync
```

### Option B: Standalone Installer (`~/.claude/`)

Installs scripts into `~/.claude/brightspace-study-sync` and copies unified `skills/` and `.claude/agents/` into `~/.claude/` (supports `--ref v0.7.2` tag pinning):

**Windows (PowerShell):**

```powershell
$env:BRIGHTSPACE_INSTALL_TARGET = "claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux:**

```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target claude
```

## 2. Course Install Guide

Choose either the automated CLI route or the 4-step manual Drive route for each Brightspace course:

- **1-Click / CLI TOC ZIP Route:** Run `course_sync.py sync --course-dir . --toc-zip-handoff <path-to-zip>` (or `/course-ingest` when `.sync_staging/toc.json` is ready) to unpack and organize the Brightspace Table of Contents ZIP locally while filtering out graded portals.
- **4-Step Manual Route (Brightspace -> Local PC -> Drive -> Gemini Web):**
  1. Open your Brightspace **Table of Contents** and click **Download** once to grab the full-course ZIP.
  2. **Unzip locally on your PC** first so you avoid Gemini Web's 10 MB per-file Drive download limit.
  3. Drag and drop the unzipped course folder into your **Brightspace Drive folder**.
  4. Prompt Gemini Web with `"I am done, organize it"`.
- **Two-Option Quota Selector Trade-Off:**
  - **Option 1 (Automated Local / Agentic Default):** Runs local stdlib scripts and hooks in one pass with minimal interruptions.
  - **Option 2 (Gemini Web Interactive):** Requires roughly ~200 manual confirmation clicks (~13 minutes) when organizing large multi-module folders interactively.

## 3. Deterministic Hooks & Per-Course Rules

- **Lifecycle Hooks (`hooks/hooks.json` -> `scripts/run_hook.sh` -> `scripts/claude_hooks.py`):**
  - `SessionStart`: detects `<COURSE_CODE>/` workspace, active strictness level, and active source counts.
  - `UserPromptSubmit`: injects active strictness and Hard-Stop Brick reminders into `additionalContext`.
  - `PreToolUse` (`onFailure: "block"`, **exit code 2**): deterministically blocks Brightspace quiz/exam/survey and graded LTI URLs (Gradescope, Crowdmark, Mobius, WeBWorK, Pearson, McGraw-Hill, Wiley), blocks `source_add` on `NOTEBOOKLM_FORBIDDEN_PATHS` or outside `sources/` & `pages/`, blocks `WebSearch`/`WebFetch` under `level_3_locked` without `provenance_loss_confirmed`, blocks unconfirmed paid `deep-research --tier tier_2_api` or API key writes to disk, and enforces **exit-code-2** protection on `.sync_staging/gemini_handoff/` to block unsafe or unapproved writes and handoffs.
  - `PostToolUse`: warns on indirect prompt-injection patterns and HTML SSO login redirects.
  - `Stop`: reminds when a deliverable response violates active Level 2/3 Hard-Stop Brick rules.
- **Per-Course Rules (`course_sync.py init`):** Scaffolds compact (`< 120` lines) `AGENTS.md`, `CLAUDE.md`, `.claude/rules/deliverables.md` (path-scoped to `notes/**`, `drafts/**`, `**/*.docx`), and `.claude/agents/`.

## 4. Honest Model-Escalation Rule

Use fast, lightweight models for routine file indexing, metadata formatting, and template scaffolding. When a task requires multi-step derivations, formal proofs, subtle edge-case analysis, or ambiguous source reconciliation, escalate to a stronger reasoning model or flag the uncertainty explicitly instead of guessing.

## 5. Terminal CLI Parity & Environment Support (`v0.7.2`)

| Workflow | Command / Tool | Notes |
| :--- | :--- | :--- |
| Initialize Workspace | `/course-init` or `course_sync.py init` | Scaffolds 3-course baseline + `.claude/rules/deliverables.md` |
| Screen & Ingest | `/course-ingest` or `.sync_staging/` | Honors disabled inline PDFs; excludes graded LTI tools; keeps Kaltura media |
| Strictness & Quotas | `course_sync.py strictness --course-dir .` | Manages `level_1_open`, `level_2_research`, `level_3_locked`, and `--confirm-provenance-loss` |
| Source & Group Toggles | `/course-sources` or `course_sync.py sources` | Manages `01-Base-Papers`, `02-Secondary-Sources`, and quarantined `03-Discovery-Reports` |
| Configure Chat Refresh | `course_sync.py instructions --course-dir . build --summary --copy` | Builds NotebookLM custom summary + `<= 9,500` char clipboard copy with SHA-256 hash drift tracking |
| Deep Research & Full Text | `course_sync.py deep-research` / `retrieve-plan` | Quarantines discovery; verifies DOIs via CrossRef/OpenAlex + OA/Omni/Scopus/ILL steps |
| Paper Finder & Extensions | `paper_fetch.py --check-extensions` | Checks local `.brightspace-sync/extensions.json` retrieval providers (with `fallback_urls`), the `Sci-Primary` + 4 fallback placeholder chain, and `.gitignore` readiness |
| Anki & Image Occlusion | `anki_sync.py` (`export`, `lint`, `push`, `occlude`) | Generates, validates, and pushes flashcards and Image Occlusion cards to Anki |
| MCP Auto-Detection | `mcp_detect.py` | Auto-detects local MCP server configs (`~/.claude.json`, `./.mcp.json`, Antigravity) |
| Methodology & AI Log | `methodology_log.py` | Auto-saves AI disclosure and methodology log entries for course deliverables |
| Browser & Prompt Fallback | Optional GA Claude in Chrome or `--claude-fallback --copy` | Clean fallback for API-key, WSL, cloud-provider, and ZDR environments (never sets `CLAUDE_CODE_ENABLE_CFC=1`) |
| Dev Pipeline Sync | `/pipeline-sync` or `pipeline_sync.py` | Binds Doc/Sheet IDs across courses and projects; offline status, Part A/B delta pull, and `.sync_staging/drive_sync_payload.md` |
| CLI & Panel Styling | `course_sync.py style show` / `setup-check` | Neutral defaults (`cat_compact`, `#1A73E8`), ASCII `NO_COLOR`/`--plain` parity, and persistent personal overrides outside Git |
| MCP Config Locations | `~/.claude.json` (user) or `./.mcp.json` (project) | Recommended maintained `notebooklm-mcp-cli` and `54yyyu/zotero-mcp` |

## 6. Available Skills

- **Claude Workflow Skills (`extensions/claude-code/skills/`):** `/course-init`, `/course-ingest`, `/course-qa`, `/course-sources`
- **Unified Shared Skills (`skills/`):** `/setup`, `/brightspace-sync`, `/course-cloud-sync`, `/build-course-style`, `/study-sets`, `/notebook-studio`, `/notion-hub`, `/gemini-refine`, `/pipeline-sync`
