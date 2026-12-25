---
name: dev-pipeline-sync
description: Synchronize project specification revisions, deliverable ledgers, and Google Drive or Sheets trackers using a local pipeline binding and state cursor.
---

# Dev Pipeline Sync

Use this skill to keep local project deliverables, specification revisions, and remote tracking documents aligned across sessions.

## Quick Customization

Replace the `<PLACEHOLDER>` tokens below to match your project setup:

- `<WORKSPACE_ROOT>`: Absolute path to your local project repository.
- `<PIPELINE_BINDING_PATH>`: Path to your binding config (default: `.sync_staging/pipeline_binding.json`).
- `<PIPELINE_STATE_PATH>`: Path to your local revision cursor (default: `.sync_staging/pipeline_state.json`).
- `<SPEC_DOC_ID>`: Google Drive document ID for your master project specification.
- `<TRACKER_SHEET_ID>`: Google Sheets ID for your build or resource tracker.
- `<RESOURCES_LEDGER_PATH>`: Local markdown ledger path (default: `deliverables/PROJECT_RESOURCES.md`).

## Expected Binding File Schema

Create `<PIPELINE_BINDING_PATH>` in `<WORKSPACE_ROOT>` (and add `.sync_staging/` to `.gitignore` if it contains local state):

```json
{
  "sync_mode": "standard",
  "cursor_path": ".sync_staging/pipeline_state.json",
  "drive_deliverables_folder_id": "<DRIVE_FOLDER_ID>",
  "dev_pipeline_doc_id": "<SPEC_DOC_ID>",
  "build_tracker_sheet_id": "<TRACKER_SHEET_ID>"
}
```

## Workflow

1. **Pre-work revision check:**
   - Read `<PIPELINE_BINDING_PATH>` and compare the remote `<SPEC_DOC_ID>` revision against `<PIPELINE_STATE_PATH>`.
   - Skip re-reading the full specification document when the revision matches your local cursor.
   - If the revision changed, read the updated sections, apply any new requirements, and update `<PIPELINE_STATE_PATH>`.
2. **Deliverable registration:**
   - Immediately after creating or modifying a script, document, figure, dataset, or report, record it in `<RESOURCES_LEDGER_PATH>` using an 8-column table:
     `Resource ID | Relative Path | Type | Status | Last Updated | Purpose & Callable Summary | Drive Link / File ID | Notes`
3. **Closeout sync:**
   - Mirror new or updated rows from `<RESOURCES_LEDGER_PATH>` to `<TRACKER_SHEET_ID>` when remote sync is enabled.
   - Keep all synced notes and summaries free of em-dashes, en-dashes, and personal credentials.
