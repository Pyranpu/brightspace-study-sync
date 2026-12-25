# Architecture Separation & Domain Audit (v0.7.3)

This report consolidates the v0.7.3 modular separation pass on branch `refactor/v0.7.3-extensions` and the six parallel domain audits conducted to prepare Brightspace Study Sync for contributor-friendly, extension-driven development ahead of an eventual `v1.0.0`.

Version lock: **stays `0.7.3`** (no premature bump to `1.0.0`).

## 1. Repository Split Inventory

### Core (retained in `scripts/` and `ui/`)
- `scripts/extension_registry.py`: Pure-stdlib declarative Extension SDK (`schema_version: "1.0"`, precedence `extensions/` < `~/.brightspace-study-sync/extensions/` < `BSS_EXTENSIONS_DIR`, path-traversal/URL guards, global + per-course enable/disable state, dynamic MCP tool dispatch, CLI runner, skill sync).
- `scripts/workspace_detect.py`: Extracted core `detect_companion_plugins()` and `detect_workspace_scope()` so `study_panel_mcp.py` has zero hard dependency on `gemini_refine.py`.
- `scripts/course_sync.py`: Core course sync CLI plus new `extensions {list,enable,disable,validate,validate-all,run}` subcommand.
- `scripts/study_panel_mcp.py`: Exposes `extensions` in `build_state()`, adds `app_list_extensions` and `app_toggle_extension`, serves dynamic `tools/list` / `tools/call` for enabled extension MCP tools, delegates `_tool_app_anki_push` to `ext_anki_push`, and guards optional `gemini_refine`/`style_linter` imports.
- `ui/src/*` (`ui/dist/panel.html`): Added Extensions Manager in Settings, safe DOM-based declarative `panel_cards` rendering, and expandable flagged-line preview inside `#style-match-bar`.

### Bundled First-Party & Optional Extensions (`extensions/`)
| Extension ID | Category | Tier | Default | Legacy `scripts/` Shim(s) |
| :--- | :--- | :--- | :--- | :--- |
| `claude-code` | `adapter` | `first_party` | Enabled | (none) |
| `research` | `research` | `first_party` | Enabled | `paper_fetch.py`, `research_pipeline.py`, `zotero_sync.py` |
| `anki` | `study` | `first_party` | Enabled | `anki_sync.py` |
| `study-compilers` | `compiler` | `first_party` | Enabled | `compile_study_guide.py`, `pdf_slide_indexer.py`, `diff_docx.py` |
| `notion-hub` | `integration` | `first_party` | Enabled | (wrapper calls `course_sync.py notion-plan`) |
| `style-linter` | `study` | `first_party` | Enabled | `style_linter.py` |
| `dev-pipeline` | `dev` | `dev_optional` | Disabled | `pipeline_sync.py`, `gemini_refine.py` |

Starter template: `extensions/_template/` (skipped during normal discovery via `_` prefix; explicitly validated in CI).

### Standalone Spin-Out Repos (sibling folders)
1. **`D:\Documents\Current Documents\Projects\bss-digital-life-planner\`** (commit `6db2a12`): Quarantined `planner-demo/` + `scripts/buddy_qa.py`, cleaned 17 em dashes and 7 en dashes in `index.html`, added standalone `extension.json` (`default_enabled: false`, validates `[OK]`), gitignored runtime `planner-data.json`.
2. **`D:\Documents\Current Documents\Projects\bss-dev-pipeline\`** (commit `6610c0f`): Standalone copy of dev-pipeline scripts/skills/templates plus personal `agents/everyday-voice/` moved out of BSS core.

## 2. Consolidated Domain Audit Findings

### Domain 1: Dev-Pipeline & Personal Tooling (`dev-pipeline`, `bss-dev-pipeline`)
- **Coupling:** `pipeline_sync.py` imports only `save_json_atomic` and `utc_now_iso` from `course_sync` (easy to inline before `v1.0.0`). Copied `gemini-refine`/`pipeline-sync` skills still reference the legacy `~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py` path and personal `FxckMcp` (`127.0.0.1:9494`).
- **Dead code & drift:** Unused `COMPANION_PLUGIN_DIRS` import in `gemini_refine.py`; duplicated `_OUTER_FENCE_RE` and trigger unwrapping logic; regex mismatch (`[A-Za-z0-9_:-]*` vs `[A-Za-z0-9._-]*`); `_capture_git_diff_stat` invokes bare `git` (fails silently when GitHub Desktop `git.exe` is off `PATH`); `_sanitize_no_dashes` leaves `" ,  "` spacing (preserved for `test_pipeline_sync.py:310`).
- **Security:** `pipeline_sync.py` enforces `check_workspace_boundary`, but `gemini_refine.py` CLI flags (`--workspace`, `--input-file`, `--response-file`) lack equivalent boundary checks. In `templates/global_sync_public/scripts/global_drive_sync.py`, non-Windows `plain-v1` fallback is base64 (not encrypted, `0o600` only), `_drive_find_by_name` escapes `'` without escaping `\`, and `sync_workspace` joins `workspace / rel` without `.resolve().is_relative_to()`.

### Domain 2: Digital Life Planner (`bss-digital-life-planner`)
- **Security (High before public release):** `server.mjs:125` static file traversal guard uses `resolved.startsWith(__dirname)` without a trailing `path.sep` (sibling-prefix bypass risk). `server.mjs:99-120` POST/DELETE `/api/state` lacks Origin/CSRF checks (partially mitigated by `127.0.0.1` binding).
- **Portability & privacy:** `server.mjs:8` assumes `BSS_ROOT = path.resolve(__dirname, '..')` (won't find BSS root from a sibling checkout without config/env override); `server.mjs:58` has stale fallback version `'0.7.2'`. `index.html:1763-1886` `makeSeedState()` contains personal sample items (`UNSAT2027 Solo`, `Stream (Minecraft)`, `Friendsmas PowerPoint Night`, `Ottawa -> Montreal`) that should be generalized before public release.
- **Buddy QA (`scripts/buddy_qa.py`):** 0 ragged frames, 0 width/height jumps, 0 bare hearts, 0 illegal chars, 0 heavy `#` frames across 30 buddies (1,560 frames). Existing art audit items (left untouched):
  - 6 tier-height violations: `amphibian_M` (9 vs 6-8), `bird_M` (11 vs 6-8), `fish_M` (9 vs 6-8), `bird_L` (13 vs 9-11), `woodland_L` (12 vs 9-11), `woodland_XL` (15 vs 12-14).
  - 8 `eat` intra-loop diff warnings (>25%): `cat_M`, `cat_XL`, `reptile_XL`, `bug_M`, `bug_XL`, `bird_L`, `rodent_M`, `woodland_M`.

### Domain 3: Research & Literature (`research`)
- **Strictness & policy:** `SCI_SOURCE_CHAIN` verified empty `()`; zero shadow-library URLs or mentions. `research_pipeline.py` properly quarantines Tier 2 discovery reports (`active_for_query: False`, `is_primary_source: False`, `is_discovery_quarantined: True`). Gap: `run_deep_research()` only updates `manifest.json` if it already exists, and `paper_fetch.py` writes `unresolved_papers.md` / `browser_handoff_queue.json` into `03-Discovery-Reports/` without touching `manifest.json`.
- **Error handling & staleness:**
  - `paper_fetch.py`: `_user_agent()` still reports `0.6.1`; `resolve_pdf_candidates()` swallows network exceptions silently without appending to `failure_reasons`; redundant `if not errors:` inside `validate_extensions_schema()`.
  - `research_pipeline.py`: `_http_get_json()` hardcodes `BrightspaceStudySync/0.6.1 (mailto:student@example.edu)` instead of reusing `paper_fetch.resolve_polite_pool_email()`; polling uses raw `urlopen`.
  - `zotero_sync.py`: strictly enforces `http://127.0.0.1:23119/api`; however `load_csl_json()` does not catch `json.JSONDecodeError`/`OSError`, and `collection_key` uses `quote()` without `safe=""`.
- **Duplication:** CrossRef/OpenAlex/Unpaywall lookups overlap between `paper_fetch.py` and `research_pipeline.py` (consolidate in `v0.8`).

### Domain 4: Anki & Flashcards (`anki`)
- **Improvements landed in v0.7.3:** Added `mcp_anki_push`, loopback URL validation, `excluded_assessment` + path/symlink traversal guards, `html.escape` on occlusion `<img>` src, `UnicodeDecodeError` handling, and `_safe_write()` cp1252 console guard.
- **Remaining debt:** `ankiconnect_request()` itself does not enforce loopback when called directly outside `mcp_anki_push`; `push_image_occlusion()` base64-encodes entire images with no size cap; `addNotes` `None` entries for duplicates are only summarized as `added` vs `submitted`.

### Domain 5: Study Compilers & Visual QA (`study-compilers`)
- **School-specific debt (generalize before v1.0.0):** `compile_study_guide.py` hardcodes `lint_uottawa_exam_compliance()` plus uOttawa-specific regexes and `#8F001A` Garnet defaults in `generate_cheat_sheet()`. `pdf_slide_indexer.py` hardcodes `"target_deliverable": "Cheat Sheet"`.
- **Error handling:** `check_docx_visual_qa.py` now lazily guards `pymupdf`, but still swallows Word COM close/quit errors and needs a clearer non-Windows message when `win32com.client` is missing. `compile_study_guide.py` should catch `subprocess.TimeoutExpired`/`OSError` for `pdflatex`/`xelatex` and `FileNotFoundError`/`json.JSONDecodeError` in `main()`. `diff_docx.py` lets raw `BadZipFile`/`ET.ParseError` bubble up and has unused `import sys`.
- **Minor cleanup:** `compile_study_guide.py` lines 265-269 contain a no-op branch; `parse_study_notes()` records only the first `SOURCE_IMAGE_N` per paragraph.

### Domain 6: Notion Hub & Style Linter (`notion-hub`, `style-linter`)
- **Improvements landed in v0.7.3:** Hardened LaTeX stripping in `style_linter.py` (unescaped `%` comments, `\cite`/`\citep`/`\citet`/`\ref`/`\eqref`/`\label`/`\pageref`, `equation`/`align`/`verbatim`/`lstlisting`/`tikzpicture` environments, balanced-brace unwrapping for `\textbf`/`\textit`/`\emph`/`\underline`, exact 1-based line numbers). Removed dead `style_score >= 85` branch. Added `mcp_lint_style` handler and `notion_plan_cli.py` wrapper.
- **Remaining debt:** `style_linter.py` could restrict `mcp_lint_style(file_path=...)` to course/workspace roots if exposed to untrusted MCP clients; escaped `\$` currency pairs and `gather`/`multline`/`eqnarray` / `\verb|...|` are not yet handled. `notion-hub` still delegates to `course_sync.py notion-plan`.

## 3. Roadmap: v0.7.3 -> v0.8 -> v1.0.0

- **v0.7.3 (this branch):** Declarative Extension SDK, 7 bundled extensions, 2 standalone spin-outs, UI Extensions Manager + declarative cards, BSS-049 LaTeX hardening + findings preview, full domain audit.
- **v0.8 (cleanup & hardening):**
  - Fix high-priority security/correctness items (`server.mjs` trailing `path.sep` + Origin check + generalized seed data; `global_drive_sync.py` escaping & boundary guard; `zotero_sync.py` `JSONDecodeError` guard; `paper_fetch`/`research_pipeline` UA & helper consolidation; `anki_sync` loopback + image size cap).
  - Generalize `lint_uottawa_exam_compliance` and `#8F001A` defaults to institution-neutral config.
  - Inline `save_json_atomic` + `utc_now_iso` into `bss-dev-pipeline` and fix `gemini-refine`/`pipeline-sync` hardcoded paths.
  - Decompose `course_sync.py` (3,895 lines) into focused internal submodules.
- **v1.0.0 (public contributor launch):**
  - Remove legacy `scripts/` compatibility shims and duplicate root `skills/` / `templates/BSS_Atomic_v1/` copies once all callers migrate to `extensions/`.
  - Publish release notes, contributor templates, and verified 2-OS CI badge.
