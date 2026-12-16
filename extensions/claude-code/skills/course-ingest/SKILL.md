---
name: course-ingest
description: Run Mandatory 3-Gate Brightspace screening, unpack .html.zip modules, sort primary files, export deadlines, and refresh Configure Chat instructions.
argument-hint: "[--include-videos]"
disable-model-invocation: true
allowed-tools: Bash, Read
---

# Course Ingest

Run screening, ingestion, deadlines export, and instruction sync inside the current `<COURSE_CODE>/` workspace:

0. **If starting from a Brightspace 1-Click TOC ZIP (and `.sync_staging/toc.json` does not exist yet):**
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" sync --course-dir . --toc-zip-handoff "<PATH_TO_ZIP>"
   ```
1. Check `.sync_staging/toc.json` and preview Gate 1:
   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" screen-toc --course-dir . --toc .sync_staging/toc.json --table $ARGUMENTS
   ```
   Verify all quizzes, exams, surveys, Gradescope, Crowdmark, Mobius, WeBWorK, and graded `/lti/` tools are excluded while Kaltura lecture recordings stay intact.
2. Dry-run and execute ingestion + report + deadlines:
   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" ingest --course-dir . --toc .sync_staging/toc.json --downloads-dir .sync_staging/downloads --html-dir .sync_staging/html --dry-run
   python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" ingest --course-dir . --toc .sync_staging/toc.json --downloads-dir .sync_staging/downloads --html-dir .sync_staging/html
   python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" export-deadlines --course-dir . --toc .sync_staging/toc.json
   python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" report --course-dir .
   python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" instructions --course-dir . build
   ```
   Optional Claude in Chrome mode: when GA Claude in Chrome is connected in an interactive session, download non-assessment files into `.sync_staging/downloads/` while honoring disabled inline PDF download buttons.
