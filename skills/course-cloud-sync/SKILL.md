---
name: course-cloud-sync
description: "[BSS] Incrementally sync primary Brightspace course files to Google Drive (gdrive CLI) and NotebookLM (notebooklm MCP) after explicit opt-in, enforcing source isolation and Configure Chat refresh."
argument_hint: "<course_dir>"
disable_model_invocation: true
allowed_tools: Bash, Read
---

# Course Cloud Sync

Use this skill to sync a local Brightspace course workspace (`<COURSE_CODE>/` under `~/Downloads` by default, or their configured `courses_root`) to Google Drive and/or NotebookLM incrementally.

> **Plain-English Quick Guide:**
> - **Opt-In First:** Nothing uploads until you say Yes.
> - **What is the Study Panel?** Your local course dashboard to pick which PDFs AI can read, copy pairing codes, build Studio prompts, and check Local vs. Drive counts. Open it anytime by asking `"Open the Study Sources panel"` or visiting `http://127.0.0.1:9495`.
> - **Create a NotebookLM notebook (2 ways):** **Automatic** (when signed in via NotebookLM MCP, this skill creates it for you) or **Manual**: open `notebooklm.google.com` -> click **+ New notebook** -> copy the browser URL -> open **Study Panel -> Settings** -> paste it into **NotebookLM URL** -> click **Save**.
> - **What is Configure Chat?** It tells NotebookLM how to answer and keeps your course rules out of Sources so every citation chip stays clean.

## Guardrails

- **Opt-In Required:** Cloud sync is disabled by default. Never upload course materials to Google Drive or NotebookLM until the user explicitly confirms enabling that target in `<course_dir>/course_config.json`.
- **NotebookLM Source Isolation:** Upload ONLY primary course files returned by `course_sync.py sync-plan --target notebooklm` (`sources/` and `pages/`). Never upload `manifest.json`, `sync_report.md`, `course_config.json`, `AGENTS.md`, `CLAUDE.md`, `style-guides/`, or `notebooklm_custom_instructions.txt` as NotebookLM Sources.
- **No Excluded Assessments:** Never upload items marked `excluded_assessment` or `needs_manual_action`.

## Step 1: Inspect Config and Opt-In State

Read `<course_dir>/course_config.json`. Check:
- `sync.google_drive.enabled` and `sync.google_drive.folder_id` / `folder_name`
- `sync.notebooklm.enabled` and `sync.notebooklm.notebook_url`

If the requested target (`google_drive` or `notebooklm`) has `enabled: false`, ask the user to confirm enabling it (and confirm the Drive folder name or NotebookLM notebook name/URL), then update `course_config.json`.

## Step 2: Single-Folder Google Drive Sync (`course_sync.py drive-upload`)

For courses with 15+ files, you can delegate Steps 2 and 3 to the `brightspace-sync-worker` subagent so upload state stays out of the main chat context.

1. Check opt-in and pending items:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py sync-plan \
     --course-dir "<course_dir>" \
     --target google_drive
   ```
   *(All course sources live inside one `<COURSE_CODE>` Google Drive folder. If exit code is `2`, cloud sync for Google Drive is not enabled; stop and confirm opt-in first.)*
2. If `sync.google_drive.folder_id` is empty, inspect existing Drive folders with `gdrive readonly ls <root_folder_id> --max 0 --json` (note: `gdrive readonly ls --json` returns a top-level JSON array, not `{files: [...]}`) to locate or create the single `<COURSE_CODE>` folder using `gdrive mutate mkdir`. Save `folder_id` in `course_config.json` under `sync.google_drive.folder_id`.
3. Run the resilient batch uploader in one command (set `NotificationTimeoutSeconds: 300` for batches of 50+ files or >500 MB):
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py drive-upload \
     --course-dir "<course_dir>"
   ```
   `drive-upload` queries `gdrive readonly ls <folder_id> --max 0 --json`, skips files already present in Drive (recording their existing file IDs), stages `P_<module>_<file>.md` names cleanly, retries HTTP `403`/`429` (`RATE_LIMIT_EXCEEDED`) with `5s, 15s, 30s` backoff, and saves `manifest.json` atomically even if interrupted. If a `gdrive mutate` sandbox policy denial appears, request `ask_custom_permission` once for `gdrive.write({"id":"*"})` and re-run `drive-upload`.

## Step 3: NotebookLM Sync (`notebooklm` MCP)

1. Check `notebooklm` MCP authentication via `server_health`. If `authenticated` is `false`, call `auth_setup(show_browser=true)` so the user can sign in cleanly, then stop and wait for confirmation. Optionally run `get_usage` and persist it via `course_sync.py record-nlm-usage` so Study Sources shows live headroom.
2. Generate the pending NotebookLM sync plan (`items` with `drive_url`, plus `to_remove`) and refresh `notebooklm_custom_instructions.txt`:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py sync-plan \
     --course-dir "<course_dir>" \
     --target notebooklm
   ```
   *(If `over_source_cap` is `true`, run `bundle-nlm --course-dir "<course_dir>"` first or raise `sync.notebooklm.max_sources` up to `300` on Pro accounts.)*
3. If `sync.notebooklm.notebook_url` is empty, try `notebook_create` (`<COURSE_CODE> - Primary Course Sources`). If `notebook_create` fails on an updated NotebookLM homepage selector, either ask the user to paste a fresh empty notebook URL or clone an owned notebook via RPC `notebook_copy` and wipe copied sources from the copy with `source_delete` until `source_list` returns `count == 0`. Store `notebook_url` and `notebook_id` in `course_config.json`.
4. Link/upload **strictly sequentially** (one `source_add` call at a time, never parallel on the shared Add Sources dialog) for the files in `items`:
   - Prefer `source_add(source_type="google_drive", url=item["drive_url"], title=item["drive_upload_name"])` when `drive_url` is present (avoids MCP local-path allowlist errors).
   - For `.md` lesson pages (or if Drive link is unavailable), use `source_add(source_type="text", title=..., text=<markdown body>)`.
   - Call `source_list` once after adding the batch to resolve each uploaded `source_id`, then update `manifest.json` in a single call using `--batch-json` (pass `-` for stdin or a JSON file path of `[{"topic_id": "...", "remote_id": "..."}]`):
     ```bash
     python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py mark-synced \
       --course-dir "<course_dir>" \
       --target notebooklm \
       --batch-json "<batch_updates.json>"
     ```
   *(Tip: for 30+ sources, you can also open the single `<COURSE_CODE>` folder inside NotebookLM's Add Sources -> Drive dialog and press `Ctrl+A` in 1 click, then match IDs from `source_list` and record them with `--batch-json`.)*
5. For any items listed in `to_remove` (unchecked or no longer eligible while still indexed in NotebookLM), remove them remotely using `source_delete` (by `source_id` = `notebooklm_source_id` or `source_name` fallback) and record removal:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py mark-synced \
     --course-dir "<course_dir>" \
     --target notebooklm \
     --topic-id "<topic_id>" \
     --removed
   ```
6. Push updated `<course_dir>/notebooklm_custom_instructions.txt` (strictly capped at `<= 9,500` characters by `scripts/instructions_builder.py`) using the **3 Configure Chat Push Tiers**:
   - **Tier 1 (MCP First via `chat_configure`):** Call `chat_configure` passing ALL three parameters together every time (`goal="custom"`, `custom_prompt=<instructions>`, `response_length=<default|longer|shorter>`) so `notebooklm-py` never resets omitted settings. Afterward, run `course_sync.py instructions --course-dir "<course_dir>" build --mark-synced`.
   - **Tier 2 (Authenticated Browser Modal):** If `chat_configure` is unavailable, open **Notebook configuration > Configure Chat > Custom** via the Antigravity `browser` subagent (or optional Claude in Chrome), paste `notebooklm_custom_instructions.txt`, verify persistence by reopening the modal, and run `--mark-synced`.
   - **Tier 3 (Clipboard Fallback):** Run `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py instructions --course-dir "<course_dir>" build --copy` so the student can paste the verified text manually.
7. If any Sources were added, removed, or toggled (`sources_dirty_chat_reset_needed == true` or items were changed in this run), automatically call `delete_chat_history` (RPC-backed) on the course notebook URL so prior turns never leak stale bracketed passage numbers, and clear the dirty flag:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py mark-synced \
     --course-dir "<course_dir>" \
     --target notebooklm \
     --clear-chat-reset
   ```

## Step 4: Refresh Study Sources Panel

Call `open_study_sources` with `{"course_dir": "<course_dir>"}` so the **Study Sources** side-pane tab updates the lock status, pending sync counts, and quota pool indicator.

## What to do next

Tell the student to paste the command they want as the first line of a new chat message:
- **Make flashcards, quizzes, or mind maps (NotebookLM quota):** Paste `/notebook-studio flashcards` (or `/notebook-studio quiz`).
- **Make local Cheat Sheets or practice drills:** Paste `/study-sets`.
- **Inspect or toggle individual files:** Ask `"Open the Study Sources panel"` or visit `http://127.0.0.1:9495`.
- **Need to keep studying while AGY usage resets?** Use NotebookLM directly on its separate quota or Gemini Web with optional FxckMcp.
