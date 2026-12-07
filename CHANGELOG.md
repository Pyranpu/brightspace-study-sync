# Changelog

All notable releases of `brightspace-study-sync` are documented here.

## [0.3.0] - 2026-12-06

### Added
- **Google Drive 2-Bucket Split (`sync-plan --target google_drive`):** Splits Drive uploads into a flat `NotebookLM-Sources/` bucket (with collision-free `P_<module>_<file>.md` page names ready for 1-click `Ctrl+A` NotebookLM Drive import or sequential Drive-ID linking) and categorized `Extra-Not-In-Notebook/` subfolders (`drive_bucket`, `drive_subpath`, `drive_upload_name`).
- **NotebookLM Studio Generator & Custom Chat Bar (`skills/notebook-studio/SKILL.md`, `ui/`):** Added a collapsible Studio Generate drawer in the Study Sources side panel covering all 9 NotebookLM outputs (`flashcards`, `quiz`, `mind_map`, `audio_overview`, `video`, `presentation`, `report`, `infographic`, `data_table`) with optional `focus`, `language`, and `video_style` fields, plus an inline Custom Chat bar dispatching grounded `notebook_ask` prompts.
- **3-Pool Quota Router & Cached `get_usage` Badge (`record-nlm-usage`):** Embedded Antigravity/NotebookLM/Gemini stage routing guidance in course `AGENTS.md`, skills, and `README.md`, and surfaced live cached NotebookLM `5h` / `Wk` quota percentages in the Study Sources status strip.
- **Claude Code Slash-Command Parity (`extensions/claude-code/`):** Auto-scaffolds a Claude-native `CLAUDE.md` (`local_only` grounding) plus five `.claude/commands/*.md` slash commands (`/course-ingest`, `/course-qa`, `/study-sets`, `/style-diff`, `/drive-split`) during `course_sync.py init`.
- **Two-Way NotebookLM Sync & Remove Tracking:** Added `to_remove` / `remove_count`, `notebooklm_source_id` tracking, `--removed` and `--clear-chat-reset` flags on `mark-synced`, and an `NLM Remove` pill in Study Sources.

### Fixed
- **Installer Resilience (`install.ps1`, `install.sh`):** Upgraded non-git and locked Windows plugin directories in place, removed junctions safely, added GitHub ZIP/tarball fallback when `git` is missing or blocked, skipped Windows Store `python.exe` stubs, and wrote BOM-less UTF-8 `mcp_config.json`.
- **Brightspace `ContentService` Video Screening:** Classified Brightspace Media Library (`TypeIdentifier: "ContentService"`) recordings in Screen 1 `_is_video_topic` (live verified on `MAT2384`: `21` videos bookmarked, `0` manual-action flags).
- **Drive Path-Traversal & Bundle Persistence:** Enforced `is_primary_local_path()` in Google Drive `sync-plan`, preserved valid `ModuleBundle` items across subsequent `ingest` runs, and sequentially avoided shared NotebookLM Add Sources modal races.

### Verified
- Full `unittest` suite (`18/18` passing), clean `MAT2384` re-ingest (`64` PDFs + `21` bookmarked videos), live Study Sources lock verification, and live NotebookLM RPC `notebook_copy` + wipe, Drive-linked `source_add`, `generate_study_aid` flashcards, `notebook_ask`, `delete_chat_history`, and `get_usage` on `GNG5301-609656`.

## [0.2.0] - 2026-12-06

### Added
- **Interactive Personal Onboarding (`profile-init`, `profile-show`, `setup`):** Saves first-run preferences (`student_name`, `courses_root`, `study_style`, default opt-in Drive/NotebookLM sync, lock mode) outside the git repo at `~/.brightspace-study-sync/profile.json` and inherits them on `init`.
- **Mandatory 3-Gate Screening Pipeline:**
  - **Screen 1 (`screen-toc`):** Pre-download TOC gate that strictly excludes `Quiz`/`Exam`/`Survey`/`ActivityType: 4`/`quickLink?...type=quiz`, skips already-cached files, and bookmarks large/raw videos (`.mp4`, `.mov`, `.mkv`, etc.) by default unless `--include-videos` is passed.
  - **Screen 2 (`validate_downloaded_file`):** Pre-ingest integrity check verifying non-empty sizes, PDF/ZIP/Office magic bytes, and rejecting HTML SSO login redirects saved under binary extensions.
  - **Screen 3 (Post-Ingest Audit & Fast Recall):** Records `screen_summary` in `manifest.json` and `sync_report.md`, validates NotebookLM source-lock extension compatibility, and generates `COURSE_INDEX.md` plus per-module digests under `notes/summaries/`.
- **Study Sets Generator (`skills/study-sets/SKILL.md`):** Creates Anki-ready CSV flashcards, practice drills, Socratic walkthroughs, and cheat sheets under `notes/study-sets/` strictly anchored to primary course files (and locked NotebookLM notebooks when `strict_notebooklm` is enabled).
- **Deadlines & Calendar Export (`export-deadlines`):** Generates `DEADLINES.md` and RFC 5545 `course.ics` automatically during `ingest` whenever due dates appear in synced metadata.
- **NotebookLM 50-Source Cap Guard & Module Bundler (`bundle-nlm`):** Flags courses exceeding 45 active sources and merges extracted Markdown pages per module under `pages/_bundled/` so an entire course fits inside one free NotebookLM notebook.
- **1-Line Cross-Platform Installers (`install.ps1`, `install.sh`):** Clones directly into `~/.gemini/config/plugins/brightspace-study-sync`, auto-detects `python` vs `python3` in `mcp_config.json`, and avoids Windows junction pitfalls.
- **Study Sources UI Upgrades:** Added live `3/3 Screens OK` / warning badge, `Non-NLM` pill for unsupported file extensions, and one-click **Course Index** button.

### Fixed
- **Incremental Re-Sync Preservation:** Weekly `ingest` runs without re-downloading prior weeks no longer overwrite cached `downloaded`/`extracted_html` manifest entries with `needs_manual_action`.
- **NotebookLM Lock Accuracy:** Excluded unsupported extensions (`.zip`, `.mp4`, `.xlsx`) from defaulting to `active_for_query: true` and enforced extension checks in both `compute_lock_status` and `study_panel_mcp.py`.
- **Shared Path Traversal Guard:** Centralized `is_primary_local_path()` in `course_sync.py` (blocking `..` segments and forbidden metadata paths) and removed duplicate logic from `study_panel_mcp.py`.
- **Skill Command Paths:** Replaced unset `${PLUGIN_ROOT}` shell references in all `SKILL.md` files with concrete global plugin paths.
- **Windows Shell-Safe Filenames:** Stripped `&` in `sanitize_windows_segment` and `sanitize_windows_filename` so Windows `.cmd` CLI wrappers (such as `gdrive.cmd`) never split uploaded paths.

### Verified
- Expanded `unittest` suite (`16/16` passing across `tests/test_brightspace_sync.py` and `tests/test_study_panel_mcp.py`), live 3-gate Brightspace harvest and incremental Google Drive sync (`190/190` files, `0` remaining) across 5 active courses (`MCG4190`, `CVG5314`, `GNG5301-609656`, `CVG4108`, `MAT2384`), and local `Study Sources` MCP App lock/isolation verification.

## [0.1.0] - 2026-12-06

- Initial release: pure Python 3 stdlib `course_sync.py` (`init`, `ingest`, `sync-plan`, `mark-synced`, `report`), `diff_docx.py`, pre-bundled `Study Sources` MCP App (`study_panel_mcp.py` + `ui/dist/panel.html`), skills (`brightspace-sync`, `course-cloud-sync`, `build-course-style`), extension schema docs, Claude Code adapter, and live `GNG5301` (`214833`) baseline verification.
