---
name: wrap-sync
description: End-of-session sync skill for registering deliverables in PROJECT_RESOURCES.md, uploading binary artifacts to Google Drive via SHA-256 idempotency, and mirroring resource rows to Google Sheets.
---

# Wrap Sync

Run this workflow at the end of a session (or after completing a deliverable) when `.sync_staging/pipeline_binding.json` is present in the workspace.

## Prerequisites
1. An isolated Python virtual environment at `<YOUR_SYNC_VENV>` with `google-auth`, `google-auth-oauthlib`, `requests`, `truststore`, and `certifi` installed.
2. OAuth client credentials configured at `<YOUR_CONFIG_DIR>/auth/client_secret.json` (never committed to git).
3. Workspace binding file at `.sync_staging/pipeline_binding.json`:
   ```json
   {
     "sync_mode": "standard",
     "cursor_path": ".sync_staging/pipeline_state.json",
     "drive_deliverables_folder_id": "<YOUR_DRIVE_FOLDER_ID>",
     "dev_pipeline_doc_id": "<YOUR_PIPELINE_DOC_ID>",
     "build_tracker_sheet_id": "<YOUR_TRACKER_SHEET_ID>"
   }
   ```

## Workflow Steps

### 1. Register New or Updated Deliverables
If any deliverable was created or modified without being registered yet, register it in `deliverables/PROJECT_RESOURCES.md`:
```powershell
& "<YOUR_SYNC_VENV>/python" "<YOUR_GLOBAL_SYNC_DIR>/scripts/global_drive_sync.py" `
  --workspace "<YOUR_WORKSPACE_DIR>" `
  --register `
  --path "<RELATIVE_DELIVERABLE_PATH>" `
  --type "<TYPE>" `
  --purpose "<PURPOSE_AND_CALLABLE_SUMMARY>"
```

### 2. Preview Sync (Dry Run)
Verify pending uploads and Sheet mirror rows before mutating Drive or Sheets:
```powershell
& "<YOUR_SYNC_VENV>/python" "<YOUR_GLOBAL_SYNC_DIR>/scripts/global_drive_sync.py" `
  --workspace "<YOUR_WORKSPACE_DIR>" `
  --sync `
  --dry-run
```

### 3. Execute Sync
Upload changed binaries (checked by SHA-256) to Google Drive and mirror `deliverables/PROJECT_RESOURCES.md` to the `Project_Resources` tab of the bound Google Sheet:
```powershell
& "<YOUR_SYNC_VENV>/python" "<YOUR_GLOBAL_SYNC_DIR>/scripts/global_drive_sync.py" `
  --workspace "<YOUR_WORKSPACE_DIR>" `
  --sync
```

### 4. Verify Ledger
Confirm `.sync_staging/session_ledger.md` and `deliverables/PROJECT_RESOURCES.md` reflect the synced Drive File IDs and timestamps, with zero em-dashes or en-dashes.
