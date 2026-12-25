---
name: pipeline-sync
description: Sync Antigravity-to-Gemini Dev Pipeline specs and build tracker payloads uniformly across project and course workspaces without per-folder rule drift.
argument_hint: "<init|status|pull|iterate|read-response|write-payload>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write
---

# Dev Pipeline Sync (`/pipeline-sync`)

## Plain-English Quick Start (AGY -> Gemini Web -> Back to AGY + FxckMcp)

**Just trying to keep studying while your AGY usage limit resets?** You do not need the advanced tracker commands below! Use **`/gemini-refine`** instead:
1. Run `/gemini-refine` to save your current study progress to `.sync_staging/handoff.md`.
2. Open **Gemini Web** and keep working. With optional **FxckMcp**, Gemini Web reads and edits your **exact local study files** just like AGY while your AGY usage resets.
3. When quota refreshes, return to AGY and run `/gemini-refine` to review and pull `.sync_staging/response.md` back in.

Use the advanced section below **only** when syncing a Google Doc Dev Pipeline (`Spec Rev` / `LIVE_INBOX`) and Build Tracker Sheet.

---

## Advanced / Dev Pipeline

Use this skill in any project or course workspace (e.g., `<PROJECTS_DIR>/*` or `<COURSES_DIR>/*`) to bind a Dev Pipeline Google Doc and Build Tracker Sheet, inspect local spec revisions offline, pull Part A deltas with Drive rate-limit fallback, and run the Doc-native and local-staging `handoff -> result -> iterate` loop.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\pipeline_sync.py"` on Windows PowerShell.

## Guardrails

- **Split by Altitude:** Keep micro-iterations (code edits, diffs, prompt tweaks) inside Antigravity (`/plan`, `/grill-me`, `/ponytail-review`). Reserve Gemini Web for macro-iterations (architecture, `Spec Rev` updates, free Deep Research) through the bound Dev Pipeline Doc or local `.sync_staging/` files.
- **Cross-Workspace Sandbox Guard:** All write commands (`init`, `pull`, `iterate`, `read-response`, `write-payload`) block writes when `--workspace` sits outside the active workspace (`cwd` or `--active-workspace`), exiting with code `2` and a switch-workspace prompt unless `--allow-outside-workspace` is explicitly passed.
- **Persistent Bindings vs. Gitignored Cursor:**
  - Course folders (`course_config.json` present) store bindings under `sync.pipeline`.
  - Project folders store bindings under top-level `pipeline` in `.brightspace-sync/gemini_state.json`.
  - Sync cursors live in gitignored `.sync_staging/pipeline_state.json` (`spec_rev`, `modules`, `last_synced_utc`, `last_error`). Legacy cursors (`last_pipeline_rev.txt`, `last_style_pipeline_rev.json`) are read as non-destructive fallbacks.
- **Offline & SSL Resilience:** `status` makes zero network calls. `pull` retries `403`, `429`, and `SEC_E_UNTRUSTED_ROOT` up to 3 times with exponential backoff (`1s`, `2s`, `4s`), then records `last_error` and returns exit `0` with `offline_fallback: true` using cached state.
- **Strict Approval Gate:** Always preview the sanitized response from `read-response` or `pull` to the user before executing any returned prompt.

## Commands

1. **Initialize workspace binding:**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py init \
     --workspace "." \
     --doc-id "<DEV_PIPELINE_DOC_ID>" \
     --sheet-id "<BUILD_TRACKER_SHEET_ID>" \
     --project-type "<course|project>"
   ```

2. **Check status offline (zero blocking):**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py status --workspace "."
   ```

3. **Package an iteration handoff (`handoff.md` + `drive_sync_payload.md` + `session_ledger.md`):**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py iterate \
     --workspace "." \
     --comments "What changed and what to refine next" \
     --triggers "/plan,/ponytail-review"
   ```
   Automatically captures `git diff --stat` (unless `--no-git-diff` is passed), keeps all `/commands` and `@mentions` bare, and writes `.sync_staging/handoff.md` plus `.sync_staging/drive_sync_payload.md` for `gws-docs` `LIVE_INBOX` updates.

4. **Pull Spec Rev & Part A delta (with Part B truncation):**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py pull --workspace "." --write-payload-on-error
   ```
   Reads only up to `PART B` unless `Spec Rev` changes a Part B invariant or `--include-part-b` is passed.

5. **Read & sanitize local response (`.sync_staging/response.md`):**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py read-response --workspace "."
   ```
   Strips outer code fences, unwraps backticks/quotes around bare triggers, removes em/en dashes, logs to `.sync_staging/session_ledger.md`, and returns the prompt behind the approval gate.

6. **Generate standardized write-back payload:**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py write-payload \
     --workspace "." \
     --summary "Plain-English Part A summary" \
     --commit "<commit_hash>" \
     --status-note "Ready for Gemini Web reconciliation"
   ```
   Writes `.sync_staging/drive_sync_payload.md` ready for Drive write-back or one-paste Gemini Web reconciliation.

## What to do next

Tell the user clearly what was written under `.sync_staging/` and offer these copy-ready commands to paste as the first line of a new chat message:
- **Student-friendly AGY -> Gemini Web -> Back to AGY handoff:** Paste `/gemini-refine`.
- **Check local binding/spec status offline:** Paste `/pipeline-sync status`.
- **Read and review a saved Gemini reply:** Paste `/pipeline-sync read-response`.
- **See how NotebookLM and FxckMcp stretch free quota:** Paste `/features quota`.
