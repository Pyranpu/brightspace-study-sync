---
name: brightspace-sync
description: Interactively onboard a student, run Mandatory 3-Gate Screening on a Brightspace course, save and sort all study files with auto-summaries and deadlines, refresh Study Sources, and launch instant study sets.
---

# Brightspace Sync

Use this skill whenever a student pastes a Brightspace course URL to build a clean, isolated study workspace (`~/Documents/Brightspace-Courses/<COURSE_CODE>/`).

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py"` on Windows PowerShell. (Do not rely on `${PLUGIN_ROOT}` inside shell commands; Antigravity only expands it inside `mcp_config.json`.)

## Guardrails

- **Strict Assessment Boundary:** Never open, scrape, download, or automate graded quizzes, exams, tests, surveys, or active timed assessments. Skip every `Quiz`, `Exam`, `Survey`, `ActivityType: 4`, `/d2l/lms/quizzing/`, or `quickLink?...type=quiz` topic during browser extraction; keep its metadata in `toc.json` so `course_sync.py` logs it as `excluded_assessment`.
- **No Credentials in Files:** Never save cookies, bearer tokens, or passwords to disk. Authentication happens interactively in the user's browser session.
- **No Course Files in Plugin Repo:** Store all scraped files inside the target course workspace outside this plugin repository.

## Step 0: Friendly Interactive Onboarding (First Run Only)

Check if the student already has a personal profile saved:

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py profile-show
```

If `profile-show` exits `1` (`configured: false`), warmly welcome them and ask 4 quick setup questions (using `ask_question` or a single friendly message) so the plugin feels tailored to them from day one:
1. Preferred local courses folder (default `~/Documents/Brightspace-Courses`) and display name.
2. Preferred study set style (`balanced`, `exam_cram`, `deep_conceptual`, or `flashcards`).
3. Enable opt-in Google Drive backup by default? (`false` unless they say yes).
4. Enable strict NotebookLM primary-source lock by default? (`false` unless they say yes).

Save their choices immediately via:

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py profile-init \
  --name "<NAME>" --root "<ROOT>" --study-style "<STYLE>" [--drive-enabled] [--notebooklm-enabled --lock-mode strict_notebooklm]
```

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

## Step 3: Screen 1 (Pre-Download TOC Gate) + Browser Downloads

Invoke the `browser` subagent with `Model: "flash"`:

1. **Navigate & Authenticate:** Open `<BRIGHTSPACE_URL>`. If redirected to SSO or 2FA login, pause cleanly and ask the user to sign in inside the browser window, then resume.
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

First preview with `--dry-run`, then run the full ingest (Screen 2 checks magic bytes and rejects empty or SSO-HTML redirects; Screen 3 sorts/renames files, preserves cached prior weeks, writes `manifest.json`, `sync_report.md`, `COURSE_INDEX.md`, `notes/summaries/*.md`, `DEADLINES.md`, and `course.ics`):

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py ingest \
  --course-dir "<course_dir>" \
  --toc "<course_dir>/.sync_staging/toc.json" \
  --downloads-dir "<browser_downloads_dir>" \
  --html-dir "<course_dir>/.sync_staging/html" \
  --dry-run
```

Then run without `--dry-run`. If any items fail Screen 2 or remain in `sources/99-Unsorted/`, surface them clearly (optionally renaming unsorted files with `locked: true`).

## Step 5: Summarize, Open Study Sources, and Launch Study Sets

1. Read `<course_dir>/sync_report.md` and present a concise summary of all 3 screening gates, `COURSE_INDEX.md`, `notes/summaries/`, and any `needs_manual_action` items.
2. Call `open_study_sources` with `{"course_dir": "<course_dir>"}` so the **Study Sources** side-pane tab updates immediately.
3. Offer the student two instant next steps tailored to their profile:
   - Run `/study-sets` now to generate Anki flashcards, practice problems, or a cheat sheet from the newly synced course.
   - Run `/course-cloud-sync` if they want to mirror primary files to Google Drive or lock a NotebookLM notebook (and run `bundle-nlm` first if > 45 active sources).
