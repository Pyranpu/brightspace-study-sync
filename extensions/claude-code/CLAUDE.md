# Claude Code Adapter for Brightspace Study Sync

Run **Brightspace Study Sync** directly inside **Claude Code** as a native Claude Code plugin (`.claude-plugin/plugin.json`, `hooks/hooks.json`, unified root `skills/`, plus 4 Claude-native workflow skills in `extensions/claude-code/skills/`) or via the standalone installer (`--target claude` or `--target both`). Both platforms share one Python 3.10+ stdlib core (`course_sync.py`, `strictness.py`, `instructions_builder.py`, `research_pipeline.py`, `claude_hooks.py`, `diff_docx.py`, `gemini_refine.py`, `pipeline_sync.py`).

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

Installs scripts into `~/.claude/brightspace-study-sync` and copies unified `skills/` and `.claude/agents/` into `~/.claude/` (supports `--ref v0.6.0` tag pinning):

**Windows (PowerShell):**

```powershell
$env:BRIGHTSPACE_INSTALL_TARGET = "claude"; irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.ps1 | iex
```

**macOS / Linux:**

```bash
curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/main/install.sh | bash -s -- --target claude
```

## 2. Deterministic Hooks & Per-Course Rules

- **Lifecycle Hooks (`hooks/hooks.json` -> `scripts/run_hook.sh` -> `scripts/claude_hooks.py`):**
  - `SessionStart`: detects `<COURSE_CODE>/` workspace, active strictness level, and active source counts.
  - `UserPromptSubmit`: injects active strictness and Hard-Stop Brick reminders into `additionalContext`.
  - `PreToolUse` (`onFailure: "block"`): blocks Brightspace quiz/exam/survey and graded LTI URLs (Gradescope, Crowdmark, Mobius, WeBWorK, Pearson, McGraw-Hill, Wiley), blocks `source_add` on `NOTEBOOKLM_FORBIDDEN_PATHS` or outside `sources/` & `pages/`, blocks `WebSearch`/`WebFetch` under `level_3_locked` without `provenance_loss_confirmed`, and blocks unconfirmed paid `deep-research --tier tier_2_api` or API key writes to disk.
  - `PostToolUse`: warns on indirect prompt-injection patterns and HTML SSO login redirects.
  - `Stop`: reminds when a deliverable response violates active Level 2/3 Hard-Stop Brick rules.
- **Per-Course Rules (`course_sync.py init`):** Scaffolds compact (`< 120` lines) `AGENTS.md`, `CLAUDE.md`, `.claude/rules/deliverables.md` (path-scoped to `notes/**`, `drafts/**`, `**/*.docx`), and `.claude/agents/`.

## 3. Terminal CLI Parity & Environment Support

| Workflow | Command / Tool | Notes |
| :--- | :--- | :--- |
| Initialize Workspace | `/course-init` or `course_sync.py init` | Scaffolds 3-course baseline + `.claude/rules/deliverables.md` |
| Screen & Ingest | `/course-ingest` or `.sync_staging/` | Honors disabled inline PDFs; excludes graded LTI tools; keeps Kaltura media |
| Strictness & Quotas | `course_sync.py strictness --course-dir .` | Manages `level_1_open`, `level_2_research`, `level_3_locked`, and `--confirm-provenance-loss` |
| Source & Group Toggles | `/course-sources` or `course_sync.py sources` | Manages `01-Base-Papers`, `02-Secondary-Sources`, and quarantined `03-Discovery-Reports` |
| Configure Chat Refresh | `course_sync.py instructions build --copy` | Enforces `<= 9,500` chars + SHA-256 hash drift tracking |
| Deep Research & Full Text | `course_sync.py deep-research` / `retrieve-plan` | Quarantines discovery; verifies DOIs via CrossRef/OpenAlex + OA/Omni/Scopus/ILL steps |
| Browser & Prompt Fallback | Optional GA Claude in Chrome or `--claude-fallback --copy` | Clean fallback for API-key, WSL, cloud-provider, and ZDR environments (never sets `CLAUDE_CODE_ENABLE_CFC=1`) |
| Dev Pipeline Sync | `/pipeline-sync` or `pipeline_sync.py` | Binds Doc/Sheet IDs across courses and projects; offline status, Part A/B delta pull, and `.sync_staging/drive_sync_payload.md` |
| MCP Config Locations | `~/.claude.json` (user) or `./.mcp.json` (project) | Recommended maintained `notebooklm-mcp-cli` and `54yyyu/zotero-mcp` |

## 4. Available Skills

- **Claude Workflow Skills (`extensions/claude-code/skills/`):** `/course-init`, `/course-ingest`, `/course-qa`, `/course-sources`
- **Unified Shared Skills (`skills/`):** `/setup`, `/brightspace-sync`, `/course-cloud-sync`, `/build-course-style`, `/study-sets`, `/notebook-studio`, `/notion-hub`, `/gemini-refine`, `/pipeline-sync`
