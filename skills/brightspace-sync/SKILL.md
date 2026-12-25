---
name: brightspace-sync
description: Run Mandatory 3-Gate Screening on a Brightspace course, sort study files with auto-summaries and deadlines, refresh Study Sources, optionally build a Notion Course Hub, and prepare NotebookLM study workflows.
argument_hint: "<BRIGHTSPACE_URL or .sync_staging path>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write, Edit
---

# Brightspace Sync

Use this skill whenever a student pastes a Brightspace course URL to build a clean, isolated study workspace (`~/Documents/Brightspace-Courses/<COURSE_CODE>/`, or their configured `courses_root`).

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py"` on Windows PowerShell. (Do not rely on `${PLUGIN_ROOT}` inside shell commands; Antigravity only expands it inside `mcp_config.json`.)

## Guardrails

- **Strict Assessment & LTI Boundary:** Never open, scrape, download, or automate graded quizzes, exams, tests, surveys, Gradescope, Crowdmark, Mobius, WeBWorK, Pearson, McGraw-Hill, Wiley, or graded `/lti/` links. Keep their metadata in `toc.json` so `course_sync.py` logs them as `excluded_assessment` while preserving Kaltura lecture recordings and readings.
- **Honor View-Only PDF Controls:** When a professor disables the Brightspace Download button on an inline PDF viewer, never bypass it or inspect `<iframe>` source URLs to extract protected files; record the topic as `needs_manual_action` in `sync_report.md`.
- **No Credentials in Files:** Never save cookies, bearer tokens, or passwords to disk. Authentication happens interactively in the user's browser session.
- **No Course Files in Plugin Repo:** Store all scraped files inside the target course workspace outside this plugin repository.

> **First-Time Setup (Optional):** New users can run `/setup` once to verify their connections and save default preferences, or proceed directly with default settings without blocking this sync.

## Step 1: Confirm Course Inputs

Extract `orgUnitId` from the pasted Brightspace URL (`/home/<id>`, `/content/<id>/`, or `/lessons/<id>/`). Confirm the **Course Code** (e.g., `CVG5314`) and optional **Course Title** if not obvious from the URL or course banner.

- **First-Sync Processing Choice:** If `<course_dir>/manifest.json` does not exist yet (or the user launches `/brightspace-sync` without a URL on first setup), run `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py setup-check --json` to check `Local Bridge (FxckMcp)` and offer three clear paths:
  1. **Option 1 (Recommended: Bulk Term Setup in Antigravity):** Ask the user to click **Table of Contents -> Download** on each Brightspace course page they want for the term, then confirm once the `.zip` files are in their `Downloads/` folder. Scan `Downloads/` for `.zip` archives, confirm the course code for each, extract each archive to `<course_dir>/.sync_staging/toc_unzipped/`, and run `course_sync.py init` + `course_sync.py ingest --course-dir "<course_dir>" --from-dir "<course_dir>/.sync_staging/toc_unzipped"` to arrange their full `Brightspace-Courses/` library for the term. Afterward, ask if they want to enable **Brightspace link auto-sync** (only asking for Brightspace course URLs if they opt in).
  2. **Option 2 (FxckMcp + Gemini Web Quota):** Report whether `127.0.0.1:9494` is live (or point to `docs/FXCKMCP_BRIDGE.md` if not). For each `.zip` in `Downloads/`, run `course_sync.py sync --course-dir "<course_dir>" --toc-zip-handoff "<zip_path>" --copy` to extract it safely into the jailed study folder and hand the user the copy-ready prompt to pass to Gemini Web on Gemini Web's quota.
  3. **Option 3 (Direct Browser Sync):** Continue to Steps 2 to 5 with the `browser` subagent when the user pastes a single Brightspace course URL or runs weekly delta syncs.

## Step 2: Initialize Course Workspace

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py init \
  --course "<COURSE_CODE>" \
  --title "<COURSE_TITLE>" \
  --url "<BRIGHTSPACE_URL>" \
  --org-unit-id "<ORG_UNIT_ID>"
```

After `init` creates `<course_dir>` (`<COURSE_CODE>/`), remind first-time users to open that `<COURSE_CODE>/` folder as its own Antigravity project (`File -> Open Folder`) when studying that course so **Study Sources**, `manifest.json`, `course_config.json`, and `AGENTS.md` stay isolated per course.

## Step 3: Screen 1 (Pre-Download TOC Gate) + Browser or Staging Ingestion

Pick the path matching the active platform:
- **Antigravity (`browser` subagent with `Model: "flash"`):** Open `<BRIGHTSPACE_URL>` (pausing cleanly for SSO/2FA), fetch `toc.json` to `<course_dir>/.sync_staging/toc.json`, run `screen-toc --table`, and download only eligible, downloadable files.
- **Claude Code / Fallback (`.sync_staging/` or optional GA Claude in Chrome):** Place downloaded Brightspace files in `<course_dir>/.sync_staging/downloads/` and `toc.json` in `<course_dir>/.sync_staging/toc.json` (or gather non-assessment downloads when Claude in Chrome is already connected interactively), then run `screen-toc --table`.

1. **Run Mandatory Screen 1 before downloading files:**
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py screen-toc \
     --course-dir "<course_dir>" \
     --toc "<course_dir>/.sync_staging/toc.json" \
     --table
   ```
   Confirm quiz/exam/LTI exclusions and skip raw video files (`.mp4`, `.mov`, `.mkv`, etc.) unless the user asked for `--include-videos`.
2. **Download Eligible Files & Extract HTML Pages:**
   - **Direct File Topics & Embedded `/content/enforced/` Links:** Trigger Brightspace's native Download button only when enabled. If the Download button is disabled on an inline PDF viewer, do NOT attempt an iframe bypass; leave the topic for manual review so `ingest` logs it under `needs_manual_action` in `sync_report.md`.
   - **HTML Content Topics:** Brightspace Lessons stores lesson text and attachments inside `Module.Description.Html` (extracted automatically from `toc.json`). For standalone `.html` topics, save page HTML into `<course_dir>/.sync_staging/html/<TopicId>.html`.
   - **External Links / LTI Tools:** Leave in `toc.json` for `course_sync.py` to log or exclude safely.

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
2. Call `open_study_sources` with `{"course_dir": "<course_dir>"}` so the **Study Sources** side-pane tab updates immediately. Explain in one plain sentence: the **Study Panel** (`http://127.0.0.1:9495`, or ask `"Open the Study Sources panel"`) is your local course dashboard to pick which PDFs AI can read, copy pairing codes, build Studio prompts, and check Local vs. Drive counts. If the user is still working from the parent `Brightspace-Courses` setup folder, briefly reassure them that opening `<course_dir>` (`<COURSE_CODE>/`) as its own Antigravity project keeps that course's **Study Sources** isolated from other classes.
3. **Optional Notion Master Semester Hub (`/notion-hub`):** If the Notion plugin (`antigravity-plugins-partners/plugin/notion`, hosted Notion MCP `https://mcp.notion.com/mcp`) is available and the student wants a visual dashboard across all courses, run `course_sync.py notion-plan --courses-root "<courses_root>"` and follow the `/notion-hub` workflow:
   - Uses native Notion MCP styling (`full_width: true`, `cover`, `icon`, relational `Courses` / `Assessments & Deadlines` / `Modules & Readings` databases, Gallery/Calendar/No Due Date views, and per-course filtered linked views) with built-in **Swamp / Frog Pond** or **Clean Minimal** presets, or clones an existing Marketplace starter template.
   - Persists synced IDs via `course_sync.py mark-synced --target notion` so weekly re-syncs never create duplicate rows.
   - Keeps **NotebookLM** strictly focused on active primary readings (never sync Notion hub exports or course trackers into NotebookLM Sources).
4. **NotebookLM Quick Note (Only If Not Linked Yet):**
   - **2 ways to create your notebook:** Automatic (via `/setupfull course` when signed in to NotebookLM) or Manual (`notebooklm.google.com` -> **+ New notebook** -> copy browser URL -> open **Study Panel -> Settings** -> paste into **NotebookLM URL** -> click **Save**).
   - **What is Configure Chat?** It tells NotebookLM how to answer and keeps your course rules out of Sources so citation chips stay clean.

## What to do next

Give the student these exact copy-ready options (tell them to paste one as the first line of a new chat message):
- **Link NotebookLM & lock your source rules:** Paste `/setupfull course` (auto-detects your synced course so nothing gets re-downloaded).
- **Push your clean slides to Drive & NotebookLM:** Paste `/course-cloud-sync`.
- **Make flashcards/quizzes right after syncing (NotebookLM quota):** Paste `/notebook-studio flashcards`.
- **Optional upgrades:** `/notion-hub` (semester dashboard), `/build-course-style` (match your own writing style), or `/features` (quick tour of everything).
- **Anki fallback rule (agent-only):** Only suggest `/study-sets` for Anki flashcards if NotebookLM sync hits trouble and the user still wants flashcards, if the active runtime is Claude, or if the student specifically asks for an Anki deck.
