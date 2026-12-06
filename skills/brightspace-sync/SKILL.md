---
name: brightspace-sync
description: Scrape an authenticated Brightspace course into a clean, categorized local study workspace using the browser subagent and course_sync.py, excluding all graded assessments and refreshing the Study Sources panel.
---

# Brightspace Sync

Use this skill to download and organize a Brightspace course into an isolated local study workspace (`~/Documents/Brightspace-Courses/<COURSE_CODE>/`).

## Guardrails

- **Strict Assessment Boundary:** Never open, scrape, download, or automate graded quizzes, exams, tests, surveys, or active timed assessments. Skip every `Quiz`, `Exam`, and `Survey` topic (and any `/d2l/lms/quizzing/` URL) during browser extraction; keep its metadata in `toc.json` so `course_sync.py` logs it as `excluded_assessment`.
- **No Credentials in Files:** Never save cookies, bearer tokens, or passwords to disk. Authentication happens interactively in the user's browser session.
- **No Course Files in Plugin Repo:** Store all scraped files inside the target course workspace outside this plugin repository.

## Step 1: Confirm Course Inputs

Confirm three inputs with the user before starting (or reuse values from an existing `course_config.json`):

1. **Brightspace Course URL** (e.g., `https://lms.example.edu/d2l/home/123456` or `/d2l/le/content/123456/Home`)
2. **Course Code** (e.g., `CS201`, `ENG1100`) and optional Course Title
3. **Workspace Root** (default: `~/Documents/Brightspace-Courses`, yielding `~/Documents/Brightspace-Courses/<COURSE_CODE>/`)

Extract `orgUnitId` from the course URL (`/home/<id>` or `/content/<id>/`).

## Step 2: Initialize Course Workspace

Run `course_sync.py init`:

```bash
python "${PLUGIN_ROOT}/scripts/course_sync.py" init \
  --course "<COURSE_CODE>" \
  --title "<COURSE_TITLE>" \
  --url "<BRIGHTSPACE_URL>" \
  --org-unit-id "<ORG_UNIT_ID>"
```

Pass `--root "<ROOT>"` if the user chose a custom directory.

## Step 3: Scrape TOC and Course Files (`browser` Subagent)

The `browser` subagent runs in an isolated sandbox without shell access or guest-page `page.evaluate` JS injection, and saves native browser downloads into its managed downloads folder. Invoke the `browser` subagent with `Model: "flash"` and give it these exact instructions:

1. **Navigate & Authenticate:** Open `<BRIGHTSPACE_URL>`. If redirected to an institutional SSO or 2FA login page, pause cleanly and ask the user to complete login in the browser window, then resume once the Brightspace course page loads.
2. **Tier 1 (Authenticated Valence API TOC):** Navigate directly (`page.goto`) to `${origin}/d2l/api/le/1.40/${orgUnitId}/content/toc` (falling back to `1.34`, then `1.28`). If the page renders JSON, return the raw TOC JSON in your reply so the parent agent can save `<course_dir>/.sync_staging/toc.json`.
3. **Tier 2 (DOM Fallback TOC):** Only if all API versions return 401/403/404 or non-JSON, navigate to `${origin}/d2l/le/content/${orgUnitId}/Home` (or `${origin}/d2l/le/lessons/${orgUnitId}/...`), expand the Table of Contents module tree, and extract a normalized JSON object matching `{"Modules": [{"Title": ..., "Modules": [], "Topics": [{"TopicId": ..., "Title": ..., "TypeIdentifier": ..., "Url": ..., "LastModifiedDate": ...}]}]}` in your reply.
4. **Enforce Assessment Exclusion:** Inspect every topic in the TOC. Do NOT visit or download any topic whose `TypeIdentifier` is `Quiz`, `Exam`, or `Survey` (case-insensitive) or whose `Url` contains `/d2l/lms/quizzing/`.
5. **Download Files & Extract HTML Pages:**
   - **Direct File Topics** (`TypeIdentifier` is `File`, or URL points to a document/archive like `.pdf`, `.pptx`, `.docx`, `.xlsx`, `.txt`, `.csv`, `.zip`): trigger Brightspace's native Download action (captured into the browser's downloads folder).
   - **HTML Content Topics** (Brightspace `.html` reading pages): open the topic URL (or `/content/enforced/.../*.html`), capture the page HTML/text with its `TopicId` and title, and return it to the parent agent to save into `<course_dir>/.sync_staging/html/<TopicId>.html`.
   - **External Links / LTI Tools:** Do not scrape external sites or LTI apps; leave them in `toc.json` for `course_sync.py` to log.
6. Return which TOC tier succeeded, the TOC JSON, the exact local paths of all downloaded files (and downloads directory), the captured HTML topic contents, and any topics that failed to download (expired session, DRM, or access error).

## Step 4: Preview and Ingest into Workspace

Save the returned TOC JSON to `<course_dir>/.sync_staging/toc.json` and any captured HTML pages to `<course_dir>/.sync_staging/html/<TopicId>.html`. Then pass the browser's downloads directory to `--downloads-dir` and `<course_dir>/.sync_staging/html` to `--html-dir`. First run a dry-run preview:

```bash
python "${PLUGIN_ROOT}/scripts/course_sync.py" ingest \
  --course-dir "<course_dir>" \
  --toc "<course_dir>/.sync_staging/toc.json" \
  --downloads-dir "<browser_downloads_dir>" \
  --html-dir "<course_dir>/.sync_staging/html" \
  --dry-run
```

If the user asked to review proposed renames, or if many files land in `99-Unsorted`, show the dry-run table before applying. Then run the real ingest:

```bash
python "${PLUGIN_ROOT}/scripts/course_sync.py" ingest \
  --course-dir "<course_dir>" \
  --toc "<course_dir>/.sync_staging/toc.json" \
  --downloads-dir "<browser_downloads_dir>" \
  --html-dir "<course_dir>/.sync_staging/html"
```

## Step 5: Optional Targeted Rename Pass for `99-Unsorted/`

Check `<course_dir>/sources/99-Unsorted/`. Only if files remain unsorted:

1. Inspect the filenames and brief document titles of items in `sources/99-Unsorted/` (do not dump full documents into context).
2. Propose cleaner prefixed names (`INFO_`, `L##_`, `T##_`, `A##_`, `R##_`, `REV_`) and target category folders (`00-Course-Info` through `05-Review`).
3. After user confirmation, move/rename those files and update their `local_path`, `category`, and `locked: true` fields in `<course_dir>/manifest.json` so future `ingest` runs preserve your manual organization.

## Step 6: Summarize Report and Open Study Sources

1. Read `<course_dir>/sync_report.md` and present a concise summary of counts (`downloaded`, `extracted_html`, `external_link_logged`, `excluded_assessment`, and any `needs_manual_action` items requiring user attention).
2. Call the `open_study_sources` MCP tool with `{"course_dir": "<course_dir>"}` so the **Study Sources** side-pane panel refreshes with the synced files and lock status.
3. Ask the user whether they want to review any `needs_manual_action` items or run `course-cloud-sync` to push primary sources to Google Drive or NotebookLM.
