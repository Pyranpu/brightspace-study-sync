# Master Notion Semester Hub Extension

First-party Brightspace Study Sync (`v0.7.3`) extension for planning and incrementally syncing Brightspace courses, modules, and TOC-level deadlines into a visual Master Notion Semester Hub.

## Contents

- `extension.json`: Declarative `schema_version: "1.0"` manifest (`tier: "first_party"`, `category: "integration"`, `default_enabled: true`).
- `scripts/notion_plan_cli.py`: Pure-stdlib wrapper that locates `plugin.json` by walking upward and delegates to `scripts/course_sync.py notion-plan`.
- `skills/notion-hub/SKILL.md`: Step-by-step Notion MCP workflow covering `swamp_frog`, `clean_minimal`, and `clone_template` presets.
- `tests/test_notion_hub_extension.py`: Unit tests covering manifest validity, repo-root resolution, CLI delegation, and skill parity.

## CLI Usage

Run through the extension registry:

```bash
python scripts/extension_registry.py run notion-hub notion-plan -- --courses-root "<courses_root>"
```

Or run the wrapper script directly:

```bash
python extensions/notion-hub/scripts/notion_plan_cli.py --courses-root "<courses_root>"
```

Supported flags match `scripts/course_sync.py notion-plan`:

- `--course-dir`: Optional single course workspace path.
- `--courses-root`: Root directory containing synced course folders.
- `--include-synced`: Include already-synced assessments in the output payload.

## Workspace & Isolation Guardrails

- **Opt-in writes:** Always confirm with the student before creating or modifying pages in their Notion workspace.
- **Assessment boundary:** Only TOC-level assessment titles and due dates belong in `Assessments & Deadlines`. Never download, open, or upload quiz or exam pages.
- **NotebookLM isolation:** Notion pages and trackers never enter NotebookLM Sources (`notebooklm_isolated: true`).
- **Strictness:** Respects workspace strictness settings (`respects_strictness: true`).

## Migration Map (v0.7.3)

| Asset | Legacy Path (kept for compatibility) | Extension Path |
| --- | --- | --- |
| Skill | `skills/notion-hub/SKILL.md` | `extensions/notion-hub/skills/notion-hub/SKILL.md` |
| Planner CLI | `scripts/course_sync.py notion-plan` | `extensions/notion-hub/scripts/notion_plan_cli.py` |

Root `skills/notion-hub/` remains in place during `v0.7.3` so existing references continue working.
