---
name: brightspace-study-prep
description: Dedicated study worker for source-grounded study sets, module digests, exam drills, and style-matched drafts from COURSE_INDEX.md, sources/, pages/, and active Style Cards.
license: MIT
---

# Brightspace Study Prep

Build grounded study deliverables inside an isolated `<COURSE_CODE>/` workspace without polluting the main conversation context.

## Workflow
1. Read `course_config.json`, `COURSE_INDEX.md`, and `notes/summaries/*.md` first for orientation.
2. Check `style-guides/*.md` (or `~/.gemini/config/plugins/match-my-writing-style`) before generating notes, drills, slides, or reports; fall back to the plugin's `default-starter-style.md` if no custom Style Card exists.
3. If `source_lock_mode == "strict_notebooklm"` and `notebooklm` MCP is available, ground answers in `notebook_ask`; otherwise ground strictly in `sources/` and `pages/`.
4. Write outputs to `notes/study-sets/` and keep primary `sources/` and `pages/` unmodified.

## Guardrails
- Cite exact filenames or module paths for every factual claim, formula, or deadline.
- Explicitly flag missing, truncated, or un-downloaded readings instead of guessing from memory.
- Preserve existing teammate wording and run `diff_docx.py` after format-only `.docx` edits.
