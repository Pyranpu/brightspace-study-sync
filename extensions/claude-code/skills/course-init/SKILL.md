---
name: course-init
description: Initialize an isolated Brightspace course workspace with compact AGENTS.md, CLAUDE.md, .claude/rules/deliverables.md, and subagents.
argument-hint: "<COURSE_CODE> [Title]"
disable-model-invocation: true
allowed-tools: Bash, Read, Write
---

# Course Init

Scaffold a dedicated per-course workspace using the zero-dependency Python 3 CLI:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" init \
  --course "$ARGUMENTS" \
  --root "${BRIGHTSPACE_COURSES_ROOT:-$HOME/Documents/Brightspace-Courses}"
```

Next steps for the user:
1. Move into `<COURSE_CODE>/` and place Brightspace downloads + `.sync_staging/toc.json`.
2. Run `/course-ingest` to execute 3-gate screening and generate `COURSE_INDEX.md`, `notes/summaries/`, and `DEADLINES.md`.
3. Optionally configure strictness (`level_1_open`, `level_2_research`, `level_3_locked`) via `course_sync.py strictness`.
