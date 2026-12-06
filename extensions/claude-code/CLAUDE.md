# Claude Code Adapter for Brightspace Study Sync

Use this guide to manage and study from the exact same `~/Documents/Brightspace-Courses/<COURSE_CODE>/` workspace in Claude Code that Antigravity creates and reads.

## 1. Pointing Claude Code at a Course Workspace

Open your course workspace directly in Claude Code:

```bash
cd ~/Documents/Brightspace-Courses/<COURSE_CODE>
claude
```

Keep `<PLUGIN_ROOT>` pointed at your cloned `brightspace-study-sync` directory (for example `~/.gemini/config/plugins/brightspace-study-sync` or your local clone path).

## 2. Scaffolding and Syncing via `course_sync.py`

All state updates use the zero-dependency Python 3 CLI:

```bash
# 1. Initialize a new course workspace
python "<PLUGIN_ROOT>/scripts/course_sync.py" init \
  --course "COURSE101" \
  --title "Course Title" \
  --url "https://example.brightspace.com/d2l/home/12345" \
  --org-unit-id "12345"

# 2. Preview deterministic renaming and classification before moving files
python "<PLUGIN_ROOT>/scripts/course_sync.py" ingest \
  --course-dir "~/Documents/Brightspace-Courses/COURSE101" \
  --toc "/path/to/toc.json" \
  --downloads-dir "/path/to/downloads" \
  --html-dir "/path/to/html" \
  --dry-run

# 3. Apply ingestion, compute SHA-256 hashes, and generate sync_report.md
python "<PLUGIN_ROOT>/scripts/course_sync.py" ingest \
  --course-dir "~/Documents/Brightspace-Courses/COURSE101" \
  --toc "/path/to/toc.json" \
  --downloads-dir "/path/to/downloads" \
  --html-dir "/path/to/html"

# 4. Regenerate or inspect the sync audit ledger
python "<PLUGIN_ROOT>/scripts/course_sync.py" report \
  --course-dir "~/Documents/Brightspace-Courses/COURSE101"
```

## 3. Cloud Sync Plans (Opt-In)

Check which files need uploading to Google Drive or NotebookLM (requires `sync.<target>.enabled: true` in `course_config.json`):

```bash
python "<PLUGIN_ROOT>/scripts/course_sync.py" sync-plan \
  --course-dir "~/Documents/Brightspace-Courses/COURSE101" \
  --target notebooklm
```

After uploading a topic externally, record its synced hash:

```bash
python "<PLUGIN_ROOT>/scripts/course_sync.py" mark-synced \
  --course-dir "~/Documents/Brightspace-Courses/COURSE101" \
  --target notebooklm \
  --topic-id "1001" \
  --remote-id "source-id-if-applicable"
```

## 4. Workspace Rules for Claude Code

When working inside `~/Documents/Brightspace-Courses/<COURSE_CODE>/`:

1. **Inspect `sync_report.md` and `manifest.json` first**: Check which items succeeded (`downloaded`, `extracted_html`) and which need manual download (`needs_manual_action`).
2. **Never scrape assessments**: Items marked `excluded_assessment` (quizzes, exams, surveys) must remain excluded from study automation and queries.
3. **Preserve `locked: true` paths**: Do not rename or relocate files whose manifest entry has `locked: true`.
4. **Keep primary sources isolated**: Only `sources/` and `pages/` contain primary course files. Write generated summaries, drills, or flashcards into `notes/`, and formatting Style Cards into `style-guides/`.
5. **Verify `.docx` formatting edits**: Run `python "<PLUGIN_ROOT>/scripts/diff_docx.py" original.docx revised.docx` after formatting edits so teammate wording stays intact.
