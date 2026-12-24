# Dev Pipeline & Gemini Handoff (`dev-pipeline` v0.7.3)

Optional developer-workflow extension spun out from Brightspace Study Sync core. Disabled by default (`default_enabled: false`, `tier: dev_optional`) and mirrored in the standalone repository `D:\Documents\Current Documents\Projects\bss-dev-pipeline\`.

## Migration Map (v0.7.3 -> v1.0.0)

| Asset | Legacy BSS Path | Extension Path (v0.7.3) | Standalone Repo Path | Root Action |
| --- | --- | --- | --- | --- |
| `pipeline_sync.py` | `scripts/pipeline_sync.py` | `extensions/dev-pipeline/scripts/pipeline_sync.py` | `bss-dev-pipeline/scripts/pipeline_sync.py` | Replaced with shim; remove in v1.0.0 |
| `gemini_refine.py` | `scripts/gemini_refine.py` | `extensions/dev-pipeline/scripts/gemini_refine.py` | `bss-dev-pipeline/scripts/gemini_refine.py` | Replaced with shim; remove in v1.0.0 |
| `everyday-voice` agent | `agents/everyday-voice/` | (personal; not bundled) | `bss-dev-pipeline/agents/everyday-voice/` | Moved and scheduled for removal from BSS core |
| `gemini-sync` skill | `skills/gemini-sync/` | `extensions/dev-pipeline/skills/gemini-sync/` | `bss-dev-pipeline/skills/gemini-sync/` | Copied; root kept for v0.7.3 compatibility |
| `gemini-refine` skill | `skills/gemini-refine/` | `extensions/dev-pipeline/skills/gemini-refine/` | `bss-dev-pipeline/skills/gemini-refine/` | Copied; root kept for v0.7.3 compatibility |
| `pipeline-sync` skill | `skills/pipeline-sync/` | `extensions/dev-pipeline/skills/pipeline-sync/` | `bss-dev-pipeline/skills/pipeline-sync/` | Copied; root kept for v0.7.3 compatibility |
| `global_sync_public` | `templates/global_sync_public/` | `extensions/dev-pipeline/templates/global_sync_public/` | `bss-dev-pipeline/templates/global_sync_public/` | Copied; root kept for v0.7.3 compatibility |
| `gemini_skills` | `templates/gemini_skills/` | `extensions/dev-pipeline/templates/gemini_skills/` | `bss-dev-pipeline/templates/gemini_skills/` | Copied; root kept for v0.7.3 compatibility |

## Setup Notes

- Python 3.10+ stdlib only for `pipeline_sync.py` and `gemini_refine.py`.
- Both scripts walk upward from `__file__` to locate `plugin.json` plus `scripts/course_sync.py` (or read `BSS_REPO_ROOT`) and insert core `scripts/` after this extension's `scripts/` directory so sibling imports resolve cleanly without hitting root shims.
- Validate and enable via the extension registry:
  ```powershell
  python scripts/extension_registry.py validate extensions/dev-pipeline
  python scripts/extension_registry.py enable dev-pipeline
  ```
- Optional runtime dependencies apply only to `templates/global_sync_public/scripts/global_drive_sync.py --sync` (`google-auth`, `google-auth-oauthlib`, `requests`, `truststore`, `certifi`). `--register` and `--dry-run` are stdlib-only.
- NotebookLM isolation: all handoff/state artifacts live under `.sync_staging/` or `.brightspace-sync/`, never inside NotebookLM primary sources.

## Ponytail Audit Findings

### Coupling
- `pipeline_sync.py` imports only `save_json_atomic` and `utc_now_iso` from `scripts/course_sync.py`. In v0.8/v1.0, inline those two small helpers to make `pipeline_sync.py` fully standalone.
- `gemini_refine.py` imports `course_sync` (`load_course_state`, `save_json_atomic`, `slugify`, `utc_now_iso`), `workspace_detect` (`detect_companion_plugins`, `detect_workspace_scope`, plus unused `COMPANION_PLUGIN_DIRS`), and `pipeline_sync` (`load_pipeline_binding`, `load_pipeline_state`).
- `scripts/study_panel_mcp.py` already wraps `import gemini_refine` in `try/except ImportError` with fallback stubs (`_HAS_GEMINI_REFINE = False`), so removing the root shim in v1.0.0 will not break the panel server.
- Copied `skills/gemini-refine/SKILL.md` and `skills/pipeline-sync/SKILL.md` still reference `~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py`; update those docs when removing the v0.7.3 shims in v1.0.0.
- `skills/gemini-refine/SKILL.md` also references personal bridge tooling (`FxckMcp at 127.0.0.1:9494`) and core `course_sync.py deep-research` / `retrieve-plan`.

### Dead Code & Drift
- `gemini_refine.py` imports `COMPANION_PLUGIN_DIRS` from `workspace_detect` but never references it.
- `_OUTER_FENCE_RE` and trigger-unwrapping logic are duplicated between `pipeline_sync.py` (`_sanitize_response_text`) and `gemini_refine.py` (`sanitize_returned_prompt`).
- `_WRAPPED_TRIGGER_RE` differs slightly between the two modules (`[A-Za-z0-9_:-]*` in `pipeline_sync.py` vs `[A-Za-z0-9._-]*` in `gemini_refine.py`).
- `pipeline_sync._sanitize_no_dashes` replaces `\u2014` with `", "`, which can produce `" ,  "` spacing; left unchanged in v0.7.3 because `tests/test_pipeline_sync.py` explicitly asserts that exact output.
- `pipeline_sync._capture_git_diff_stat` invokes bare `"git"`, which fails silently to `""` on Windows environments where GitHub Desktop's `git.exe` is not on `PATH`.

### Security Notes
- `pipeline_sync.py` enforces `check_workspace_boundary` (exit code `2`) on all write commands (`init`, `pull`, `write-payload`, `iterate`, `read-response`). `gemini_refine.py` CLI commands (`package`, `record-response`, `set-status`, `gemini-sync`) do not enforce `check_workspace_boundary` on `--workspace`, `--input-file`, or `--response-file`.
- `templates/global_sync_public/scripts/global_drive_sync.py` uses Windows DPAPI for token encryption, but its non-Windows `plain-v1` fallback stores base64-encoded JSON (encoding, not encryption) protected only by `0o600` file permissions.
- In `global_drive_sync.py`, `_drive_find_by_name` escapes `'` as `\'` without escaping `\` first, and `sync_workspace` joins `workspace / rel` without verifying `.resolve().is_relative_to(workspace.resolve())`.
- `gemini_refine.try_copy_to_clipboard` passes prompt text over stdin with a 5s timeout (no shell invocation or command injection).
- Zero personal credentials, tokens, or Drive IDs are bundled in this extension or its templates.
