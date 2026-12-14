---
name: pipeline-sync
description: Sync Antigravity-to-Gemini Dev Pipeline specs and build tracker payloads uniformly across D:\Documents\Projects\* and D:\Documents\Brightspace-Courses\* without per-folder rule drift.
argument-hint: "<init|status|pull|write-payload>"
disable-model-invocation: true
allowed-tools: Bash, Read, Write
---

# Dev Pipeline Sync (`/pipeline-sync`)

Use this skill in any workspace under `D:\Documents\Projects\*` or `D:\Documents\Brightspace-Courses\*` to bind a Dev Pipeline Google Doc and Build Tracker Sheet, inspect local spec revisions offline, pull Part A deltas with Drive rate-limit fallback, and generate standardized `.sync_staging/drive_sync_payload.md` write-backs.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\pipeline_sync.py"` on Windows PowerShell.

## Guardrails

- **Cross-Workspace Sandbox Guard:** All write commands (`init`, `pull`, `write-payload`) block writes when `--workspace` sits outside the active workspace (`cwd` or `--active-workspace`), exiting with code `2` and a switch-workspace prompt unless `--allow-outside-workspace` is explicitly passed.
- **Persistent Bindings vs. Gitignored Cursor:**
  - Course folders (`course_config.json` present) store bindings under `sync.pipeline`.
  - Project folders store bindings under top-level `pipeline` in `.brightspace-sync/gemini_state.json`.
  - Sync cursors live in gitignored `.sync_staging/pipeline_state.json` (`spec_rev`, `modules`, `last_synced_utc`, `last_error`). Legacy cursors (`last_pipeline_rev.txt`, `last_style_pipeline_rev.json`) are read as non-destructive fallbacks.
- **Offline & SSL Resilience:** `status` makes zero network calls. `pull` retries `403`, `429`, and `SEC_E_UNTRUSTED_ROOT` up to 3 times with exponential backoff (`1s`, `2s`, `4s`), then records `last_error` and returns exit `0` with `offline_fallback: true` using cached state.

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

3. **Pull Spec Rev & Part A delta (with Part B truncation):**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py pull --workspace "." --write-payload-on-error
   ```
   Reads only up to `PART B` unless `Spec Rev` changes a Part B invariant or `--include-part-b` is passed.

4. **Generate standardized write-back payload:**
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py write-payload \
     --workspace "." \
     --summary "Plain-English Part A summary" \
     --commit "<commit_hash>" \
     --status-note "Ready for Gemini Web reconciliation"
   ```
   Writes `.sync_staging/drive_sync_payload.md` ready for Drive write-back or one-paste Gemini Web reconciliation.
