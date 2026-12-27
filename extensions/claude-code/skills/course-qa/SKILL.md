---
name: course-qa
description: Answer course questions strictly grounded in COURSE_INDEX.md, notes/summaries/, sources/, and pages/, enforcing Level 2/3 Hard-Stop Brick quotas.
argument-hint: "<question or deliverable request>"
allowed-tools: Bash, Read, Grep, Glob
---

# Course Q&A (Grounded + Strictness Aware)

1. Inspect strictness and rubric quota status before answering or drafting a deliverable:
   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" status --course-dir . --json
   ```
2. Read `COURSE_INDEX.md` and relevant `notes/summaries/*.md` first, then verify exact claims and citations in `sources/` and `pages/`.
3. **Strictness & Hard-Stop Brick Enforcement:**
   - Under `level_2_research` or `level_3_locked`, if required primary/secondary full-text PDFs in `sources/01-Base-Papers/` or `sources/02-Secondary-Sources/` are missing (`met == false`), output ONLY the exact verbatim Hard-Stop Brick Banner (`DELIVERABLE LOCKED (LEVEL 2): ...` or `DELIVERABLE LOCKED (LEVEL 3): ...`), missing requirements, and unlock steps. Zero preview outlines, zero temporary drafts, zero passive footnotes.
   - Strictly exclude `sources/03-Discovery-Reports/` from Level 3 refereed quotas.
   - Ask the user to add any missing full-text course PDFs into `sources/01-Base-Papers/` or `sources/02-Secondary-Sources/` (directly or via the Standalone Browser Study Panel at `http://127.0.0.1:9495`) before unlocking drafting.
