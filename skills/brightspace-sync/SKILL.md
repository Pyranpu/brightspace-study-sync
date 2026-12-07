---
name: brightspace-sync
description: Run Mandatory 3-Gate Screening on a Brightspace course, sort study files with auto-summaries and deadlines, refresh Study Sources, optionally build a Notion Course Hub, and prepare NotebookLM study workflows.
---

# Brightspace Sync

Use this skill whenever a student pastes a Brightspace course URL to build a clean, isolated study workspace (`~/Documents/Brightspace-Courses/<COURSE_CODE>/`, or their configured `courses_root`).

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py"` on Windows PowerShell. (Do not rely on `${PLUGIN_ROOT}` inside shell commands; Antigravity only expands it inside `mcp_config.json`.)

## Guardrails

- **Strict Assessment Boundary:** Never open, scrape, download, or automate graded quizzes, exams, tests, surveys, or active timed assessments. Skip every `Quiz`, `Exam`, `Survey`, `ActivityType: 4`, `/d2l/lms/quizzing/`, or `quickLink?...type=quiz` topic during browser extraction; keep its metadata in `toc.json` so `course_sync.py` logs it as `excluded_assessment`.
- **No Credentials in Files:** Never save cookies, bearer tokens, or passwords to disk. Authentication happens interactively in the user's browser session.
- **No Course Files in Plugin Repo:** Store all scraped files inside the target course workspace outside this plugin repository.

> **First-Time Setup (Optional):** New users can run `/setup` once to verify their connections and save default preferences, or proceed directly with default settings without blocking this sync.

## Step 1: Confirm Course Inputs

Extract `orgUnitId` from the pasted Brightspace URL (`/home/<id>`, `/content/<id>/`, or `/lessons/<id>/`). Confirm the **Course Code** (e.g., `CVG5314`) and optional **Course Title** if not obvious from the URL or course banner.

## Step 2: Initialize Course Workspace

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py init \
  --course "<COURSE_CODE>" \
  --title "<COURSE_TITLE>" \
  --url "<BRIGHTSPACE_URL>" \
  --org-unit-id "<ORG_UNIT_ID>"
```

After `init` creates `<course_dir>` (`<COURSE_CODE>/`), remind first-time users to open that `<COURSE_CODE>/` folder as its own Antigravity project (`File -> Open Folder`) when studying that course so **Study Sources**, `manifest.json`, `course_config.json`, and `AGENTS.md` stay isolated per course.

## Step 3: Screen 1 (Pre-Download TOC Gate) + Browser Downloads

Invoke the `browser` subagent with `Model: "flash"`:

1. **Open & Authenticate:** Open `<BRIGHTSPACE_URL>`. If redirected to SSO or 2FA login, pause cleanly and ask the user to sign in inside the browser window, then resume.
2. **Fetch TOC (Tier 1 -> Tier 2):**
   - **Tier 1:** `page.goto("${origin}/d2l/api/le/1.40/${orgUnitId}/content/toc")` (fallback `1.34`, `1.28`).
   - **Tier 2:** If all API versions return 401/403/404, open `${origin}/d2l/le/content/${orgUnitId}/Home` (or `/d2l/le/lessons/${orgUnitId}/...`), expand the module tree, and extract `{"Modules": [{"Title": ..., "Modules": [], "Topics": [{"TopicId": ..., "Title": ..., "TypeIdentifier": ..., "Url": ..., "LastModifiedDate": ...}]}]}`.
   Save the full `toc.json` to `<course_dir>/.sync_staging/toc.json`.
3. **Run Mandatory Screen 1 before downloading files:**
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py screen-toc \
     --course-dir "<course_dir>" \
     --toc "<course_dir>/.sync_staging/toc.json" \
     --table
   ```
   Confirm quiz/exam exclusions and skip raw video files (`.mp4`, `.mov`, `.mkv`, etc.) unless the user asked for `--include-videos`.
4. **Download Eligible Files & Extract HTML Pages (`browser` subagent):**
   - **Direct File Topics & Embedded `/content/enforced/` Links:** Trigger Brightspace's native Download action (captured into the browser's downloads folder). If a professor disabled the Download button on an inline PDF viewer, inspect the embedded `<iframe>` `#document` source URL directly to download the raw PDF.
   - **HTML Content Topics:** Note that Brightspace Lessons often stores lesson text and attachments inside `Module.Description.Html` (which `course_sync.py` already extracts automatically from `toc.json`). For standalone `.html` topics, capture page HTML into `<course_dir>/.sync_staging/html/<TopicId>.html`.
   - **External Links / LTI Tools:** Leave in `toc.json` for `course_sync.py` to log.

## Step 4: Screen 2 (Integrity Gate) + Screen 3 (Sort, Lock, Summaries & Deadlines)

First preview with `--dry-run`, then run the full ingest (Screen 2 checks magic bytes and rejects empty or SSO-HTML redirects; `.html.zip` bundles from Brightspace are unpacked automatically to clean Markdown under `pages/` without multi-hundred-MB media blobs unless `--keep-raw-html-zips` is passed; Screen 3 sorts/renames files, preserves cached prior weeks, writes `manifest.json`, `sync_report.md`, `COURSE_INDEX.md`, `notes/summaries/*.md`, `DEADLINES.md`, and `course.ics`):

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py ingest \
  --course-dir "<course_dir>" \
  --toc "<course_dir>/.sync_staging/toc.json" \
  --downloads-dir "<browser_downloads_dir>" \
  --html-dir "<course_dir>/.sync_staging/html" \
  --dry-run
```

Then run without `--dry-run`. If any items fail Screen 2 or remain in `sources/99-Unsorted/`, surface them clearly (optionally renaming unsorted files with `locked: true`).

## Step 5: Summarize, Open Study Sources, and Optional Notion Course Hub

1. Read `<course_dir>/sync_report.md` and present a concise summary of all 3 screening gates, `COURSE_INDEX.md`, `notes/summaries/`, and any `needs_manual_action` items.
2. Call `open_study_sources` with `{"course_dir": "<course_dir>"}` so the **Study Sources** side-pane tab updates immediately. If the user is still working from the parent `Brightspace-Courses` setup folder, remind them to open `<course_dir>` (`<COURSE_CODE>/`) as its own Antigravity project so **Study Sources** tracks that course cleanly.
3. **Optional Notion Master Semester Hub (`/notion-hub`):** If the Notion plugin (`antigravity-plugins-partners/plugin/notion`, hosted Notion MCP `https://mcp.notion.com/mcp`) is available and the student wants a visual dashboard across all courses, run `course_sync.py notion-plan --courses-root "<courses_root>"` and follow the `/notion-hub` workflow:
   - Uses native Notion MCP styling (`full_width: true`, `cover`, `icon`, relational `Courses` / `Assessments & Deadlines` / `Modules & Readings` databases, Gallery/Calendar/No Due Date views, and per-course filtered linked views) with built-in **Swamp / Frog Pond** or **Clean Minimal** presets, or clones an existing Marketplace starter template.
   - Persists synced IDs via `course_sync.py mark-synced --target notion` so weekly re-syncs never create duplicate rows.
   - Keeps **NotebookLM** strictly focused on active primary readings (never sync Notion hub exports or course trackers into NotebookLM Sources).
4. Offer clear, student-friendly next steps in priority order:
   - **Match your style first (`/build-course-style`):** If the course has rubrics, sample reports, or past assignments (or if the student wants notes, slides, figures, Word docs, or Excel sheets tailored to their own style), build a Style Card first before generating study deliverables.
   - **Sync and study on NotebookLM (`/course-cloud-sync` + `/notebook-studio`):** Mirror primary files to Google Drive and lock a NotebookLM notebook (running `bundle-nlm` first if > 45 active sources), then generate flashcards, quizzes, mind maps, or audio overviews on NotebookLM's separate quota.
   - **Anki fallback rule (agent-only):** Only suggest `/study-sets` for Anki flashcards if NotebookLM sync hits trouble and the user still wants flashcards, if the active runtime is Claude, or if the student specifically asks for an Anki deck.
