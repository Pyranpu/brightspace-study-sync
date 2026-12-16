---
name: gemini-sync
description: Run the Antigravity-to-Gemini Dev Pipeline handoff and iteration loop via pipeline_sync.py, Doc-native LIVE_INBOX, and .sync_staging/ files behind an explicit approval gate.
argument_hint: "<comments or topic>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write
---

# Gemini Dev Pipeline Handoff (`/gemini-sync`)

Use this skill to bridge Antigravity and Gemini Web via `pipeline_sync.py` using your bound Dev Pipeline Doc (`LIVE_INBOX` / `Spec Rev`) and local `.sync_staging/` files instead of browser DOM scraping.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py` (and `gemini_refine.py` for legacy browser mode) on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\pipeline_sync.py"` on Windows PowerShell.

## Guardrails

- **Split by Altitude:** Keep micro-iterations (code edits, diffs, prompt tweaks) inside Antigravity (`/plan`, `/grill-me`, `/ponytail-review`). Use Gemini Web for macro-iterations (architecture, `Spec Rev` updates, free Deep Research).
- **Zero Saved API Keys:** Never write `GEMINI_API_KEY` or credentials to disk.
- **Bare Triggers Only:** Keep slash commands (`/plan`, `/ponytail-review`, `/grill-me`) and `@` mentions (`@match-my-writing-style`) completely bare (never wrapped in backticks or quotes) in handoff files and returned prompts.
- **Strict Approval Gate (Never Auto-Run):** Always show the returned prompt or `Spec Rev` delta to the user first and wait for explicit approval (**Run refined prompt**, **Send another comment to Gemini**, or **Edit or cancel**).
- **Line-1-Only Trigger & Canonical Naming:** When authoring or updating workspace rule files, keep `trigger:` on Line 1 of the YAML frontmatter. Always use the canonical term "Cheat Sheet" for condensed study guides.

## Primary Path: Doc-Native + Local Staging Loop

1. **Check State & Package Handoff:**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py status --workspace "<workspace_dir>"
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py iterate \
     --workspace "<workspace_dir>" \
     --comments "<user_comments>" \
     --triggers "/plan,/ponytail-review"
   ```
   - `iterate` auto-captures `git diff --stat`, writes `.sync_staging/handoff.md` and `.sync_staging/drive_sync_payload.md`, and logs to `.sync_staging/session_ledger.md`.
   - If a Dev Pipeline Doc is bound, append the handoff to `LIVE_INBOX` via `gws-docs` (`update_doc`). Otherwise use `.sync_staging/handoff.md` directly (or via FxckMcp at `127.0.0.1:9494`).

2. **Pull or Read Result:**
   - **Doc-Native:** Run `pipeline_sync.py pull --workspace "<workspace_dir>" --write-payload-on-error` to pull the latest `Spec Rev` and Part A delta.
   - **Local Staging:** Run `pipeline_sync.py read-response --workspace "<workspace_dir>"` to read and sanitize `.sync_staging/response.md`.

3. **Preview and Approval Gate (Never Auto-Run):**
   Display the sanitized prompt or `Spec Rev` delta cleanly to the user (keeping all `/commands` and `@mentions` bare) and **stop** until the user chooses **Run refined prompt**, **Send another comment to Gemini**, or **Edit or cancel**.

## Legacy Fallback: Browser Subagent (`gemini.google.com`)

Only when the user explicitly requests `gemini.google.com` browser automation:
1. Run `gemini_refine.py package --workspace "<workspace_dir>" --comments "<user_comments>" --output-text "<trimmed_latest_output>" --mode "<continue|new>"` (or `--claude-fallback --copy` for manual paste).
2. Invoke the `browser` subagent with `Model: "flash"`, handle `SIGN_IN_NEEDED` and 90s streaming completion, and persist via `gemini_refine.py record-response`.
3. Preview the sanitized prompt behind the strict approval gate.
