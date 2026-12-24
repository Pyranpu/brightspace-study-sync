---
trigger: always_on
---

# Global Pipeline Sync

## Binding Detection and sync_mode Dispatch
Auto-detect `.sync_staging/pipeline_binding.json` in the active workspace and dispatch by `sync_mode`:
- `brightspace_repo`: Yield pre-work Spec Rev reads to `.agents/rules/dev-pipeline-sync.md` and stdlib `scripts/pipeline_sync.py`. Use the `wrap-sync` skill for binary Drive uploads and Sheet write-back.
- `modular_style`: Preserve `.sync_staging/last_style_pipeline_rev.json` and your local plugin sync script.
- `standard`: Compare the bound Drive Spec Rev against `.sync_staging/last_pipeline_rev.txt` and skip full Doc reads when unchanged.

## End-of-Deliverable Default-Keep Rule
Immediately after creating or modifying any script, deck, PDF, figure, dataset, or report, run `global_drive_sync.py --register` to record it as `Active` in `deliverables/PROJECT_RESOURCES.md` using the 8-column schema (`Resource ID | Relative Path | Type | Status | Last Updated | Purpose & Callable Summary | Drive Link / File ID | Notes`) and append a 1-line entry to `.sync_staging/session_ledger.md`.

## Three-Way Ownership Split
- **Planning / Narrative:** Part A narrative, new `LIVE_INBOX` items, Context Log, Part B specs, and Spec Rev increments.
- **Workspace MCP:** Interactive reads and searches of bound Google Docs and Sheets.
- **`global_drive_sync.py`:** Idempotent binary Drive uploads, `Project_Resources` Sheet mirrors, `Build_Tracker` status updates, and `[APPLIED <commit/date>]` Doc tags.

## Optional Gemini-Web Closeout Split
- Teams that pair this workflow with Gemini Web may optionally opt in to having Gemini Web own final Drive Doc (`*_Dev_Pipeline`) and Sheet (`*_Build_Tracker`, `Pipeline_Metadata`, `Project_Resources`) reconciliation from a compact 3-line handoff summary (`Changed`, `Verified`, `Risk / Follow-up`) plus any `RES-###` delta.
- Standalone `wrap-sync` remains the default when not using this opt-in split, or when running explicit binary Drive uploads that cannot be pulled directly.

## Formatting and Ordering Invariants
- Keep `trigger:` on Line 1 of the YAML frontmatter block (`---` on line 0, `trigger: always_on` on line 1).
- Use zero em-dashes or en-dashes in all synced files, notes, and summaries.
