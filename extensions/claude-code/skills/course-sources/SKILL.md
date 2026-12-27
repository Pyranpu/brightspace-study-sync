---
name: course-sources
description: Manage primary course sources, smart groups, strictness levels, Configure Chat instructions, and Studio outputs from Claude Code CLI with Standalone Browser Study Panel parity.
argument-hint: "<status|toggle|strictness|instructions|studio>"
allowed-tools: Bash, Read
---

# Course Sources (CLI + Standalone Study Panel Parity)

Manage source locks, smart groups (`Project Context`, `01-Base-Papers`, `02-Secondary-Sources`, `03-Discovery-Reports`), strictness quotas, and `<= 9,500`-char Configure Chat instructions via `course_sync.py` or visually in the **Standalone Browser Study Panel** (`http://127.0.0.1:9495`):

- Inspect formatted status (paste stdout directly as live Markdown, never inside an outer code block): `python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" status --course-dir .` (add `--json` for raw JSON)
- Inspect or change CLI/panel styling: `python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" style show` / `style preset <cat_compact|minimal|plain> --global`
- List or toggle sources/groups: `python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" sources --course-dir . list` / `toggle --topic-id <ID>` / `group-toggle --group <GROUP>`
- Change strictness (requires `--confirm-provenance-loss` to leave `level_3_locked`): `python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" strictness --course-dir . --set <level_1_open|level_2_research|level_3_locked>`
- Build or copy Configure Chat instructions: `python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" instructions --course-dir . build --copy`
- List or read Studio exports under `notes/study-sets/`: `python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" studio --course-dir . list`
