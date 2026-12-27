---
name: course-init
description: Initialize an isolated Brightspace course workspace using Downloads-first defaults or a user-chosen folder, ready for direct local access and the Standalone Browser Study Panel.
argument-hint: "<COURSE_CODE> [Title]"
disable-model-invocation: true
allowed-tools: Bash, Read, Write
---

# Course Init

Scaffold a dedicated per-course workspace with zero upfront project-folder requirement using the stdlib-only Python 3.10+ CLI:

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/course_sync.py" init \
  --course "$ARGUMENTS" \
  --root "${BRIGHTSPACE_COURSES_ROOT:-$HOME/Downloads}"
```

*(Omit `--root` if you already saved a custom `courses_root` in `~/.brightspace-study-sync/profile.json`.)*

Next steps for the user:
1. Run `/course-ingest` with your Brightspace Table of Contents `.zip`, or drop the `.zip` into the **Standalone Browser Study Panel** (`http://127.0.0.1:9495`).
2. Optionally pair the **Chrome Brightspace Bridge (MV3)** extension (`extensions/chrome-brightspace-bridge/chrome-extension`) using the Pair Code in **Study Panel -> Settings**.
3. Optionally configure strictness (`level_1_open`, `level_2_research`, `level_3_locked`) via `course_sync.py strictness`.
