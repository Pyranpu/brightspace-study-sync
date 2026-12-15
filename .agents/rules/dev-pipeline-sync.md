---
trigger: always_on
description: Repo-native stdlib pipeline sync rule for brightspace-study-sync (Spec Rev 2026-12-14.17).
---

# Brightspace Study Sync Pipeline Rule

- **Pre-Work Spec Rev Check:** Use the repo-native stdlib `scripts/pipeline_sync.py` and `.sync_staging/pipeline_state.json` cursor for pre-work Spec Rev checks. Preserve the repository's zero-pip Python stdlib invariant (never add third-party imports to `scripts/pipeline_sync.py`).
- **Default-Keep Resource Tracking:** Record created or modified deliverables in `deliverables/PROJECT_RESOURCES.md` and mirror them to the `Project_Resources` Sheet tab.
- **Global Closeout Deferral:** Defer personal binary Drive uploads and Sheet write-backs to the global `wrap-sync` skill and `C:\Users\Puppy\.gemini\config\rules\global-pipeline-sync.md`.
- **Formatting & Ordering:** Keep `trigger:` on Line 1 of the YAML frontmatter (`---` on line 0, `trigger: always_on` on line 1) and use zero em-dashes or en-dashes.
