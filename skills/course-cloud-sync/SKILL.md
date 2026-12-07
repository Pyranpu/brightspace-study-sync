---
name: course-cloud-sync
description: Incrementally sync primary Brightspace course files to Google Drive (gdrive CLI) and NotebookLM (notebooklm MCP) after explicit opt-in, enforcing source isolation and refreshing the Study Sources lock panel.
---

# Course Cloud Sync

Use this skill to sync a local Brightspace course workspace (`~/Documents/Brightspace-Courses/<COURSE_CODE>/`) to Google Drive and/or NotebookLM incrementally.

## Guardrails

- **Opt-In Required:** Cloud sync is disabled by default. Never upload course materials to Google Drive or NotebookLM until the user explicitly confirms enabling that target in `<course_dir>/course_config.json`.
- **NotebookLM Source Isolation:** Upload ONLY primary course files returned by `course_sync.py sync-plan --target notebooklm` (`sources/` and `pages/`). Never upload `manifest.json`, `sync_report.md`, `course_config.json`, `AGENTS.md`, `CLAUDE.md`, `style-guides/`, or `notebooklm_custom_instructions.txt` as NotebookLM Sources.
- **No Excluded Assessments:** Never upload items marked `excluded_assessment` or `needs_manual_action`.

## Step 1: Inspect Config and Opt-In State

Read `<course_dir>/course_config.json`. Check:
- `sync.google_drive.enabled` and `sync.google_drive.folder_id` / `folder_name`
- `sync.notebooklm.enabled` and `sync.notebooklm.notebook_url`

If the requested target (`google_drive` or `notebooklm`) has `enabled: false`, ask the user to confirm enabling it (and confirm the Drive folder name or NotebookLM notebook name/URL), then update `course_config.json`.

## Step 2: Google Drive Sync (`gdrive` CLI)

1. Generate the pending Drive sync list:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py sync-plan \
     --course-dir "<course_dir>" \
     --target google_drive
   ```
   *(If exit code is `2`, cloud sync for Google Drive is not enabled; stop and confirm opt-in first.)*
2. Inspect existing Drive folders with `gdrive readonly ls` to locate or verify the target course root folder.
3. Create the course root folder and any needed category subfolders (`00-Course-Info`, `01-Lectures`, `02-Tutorials-Labs`, `03-Assignments-Projects`, `04-Readings-References`, `05-Review`, `99-Unsorted`, `pages`) using `gdrive mutate mkdir`. Save the root `folder_id` in `course_config.json`.
4. For each planned item in the `sync-plan` JSON output:
   - Upload the local file to its matching category subfolder using `gdrive mutate upload`.
   - Record the sync in `manifest.json` using the returned Drive file ID:
     ```bash
     python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py mark-synced \
       --course-dir "<course_dir>" \
       --target google_drive \
       --topic-id "<topic_id>" \
       --remote-id "<drive_file_id>"
     ```

## Step 3: NotebookLM Sync (`notebooklm` MCP)

1. Generate the pending NotebookLM sync list and refresh `notebooklm_custom_instructions.txt`:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py sync-plan \
     --course-dir "<course_dir>" \
     --target notebooklm
   ```
   *(If `over_source_cap` is `true` (> 45 sources), run `bundle-nlm --course-dir "<course_dir>"` first to consolidate Markdown lesson pages per module before uploading to NotebookLM.)*
   *(If exit code is `2`, NotebookLM sync is not enabled; stop and confirm opt-in first.)*
2. If `sync.notebooklm.notebook_url` is empty, create a new notebook with `notebook_create` (e.g., `<COURSE_CODE> - Primary Course Sources`) and store the resulting `notebook_url` (or notebook ID) in `<course_dir>/course_config.json`.
3. Upload **strictly and only** the files listed in the `sync-plan --target notebooklm` JSON output using `source_add` against the course notebook.
4. Immediately mark each uploaded item as synced:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py mark-synced \
     --course-dir "<course_dir>" \
     --target notebooklm \
     --topic-id "<topic_id>"
   ```
5. Read `<course_dir>/notebooklm_custom_instructions.txt` (strictly capped at 10,000 characters) and show it to the user so they can paste it into NotebookLM **Notebook configuration > Configure Chat > Custom**.
6. If any Sources were added, removed, or toggled (`sources_dirty_chat_reset_needed == true` or items were uploaded in this run), remind the user to **clear stale NotebookLM chat history** before asking new grounded questions, and clear `sources_dirty_chat_reset_needed` once confirmed.

## Step 4: Refresh Study Sources Panel

Call `open_study_sources` with `{"course_dir": "<course_dir>"}` so the **Study Sources** side-pane tab updates the lock status, pending sync counts, and quota pool indicator.
