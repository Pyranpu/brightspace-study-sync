---
trigger: always_on
description: Repo-native stdlib pipeline sync rule for brightspace-study-sync (Spec Rev 2026-12-14.17).
---

# Brightspace Study Sync Pipeline Rule

- **Pre-Work Spec Rev Check:** Use the repo-native stdlib `scripts/pipeline_sync.py` and `.sync_staging/pipeline_state.json` cursor for pre-work Spec Rev checks. Preserve the repository's zero-pip Python stdlib invariant (never add third-party imports to `scripts/pipeline_sync.py`).
- **Default-Keep Resource Tracking:** Record created or modified deliverables in `deliverables/PROJECT_RESOURCES.md` and mirror them to the `Project_Resources` Sheet tab.
- **Global Closeout Deferral:** Defer personal binary Drive uploads and Sheet write-backs to the global `wrap-sync` skill and `C:\Users\Puppy\.gemini\config\rules\global-pipeline-sync.md`.
- **Gemini Task-Chat Native Folders vs. FxckMcp:** Standard Gemini Web chats still rely exclusively on FxckMcp (`127.0.0.1:9494`, detached `Win32_Process.Create` for `FxckMcp.vbs`, never base64-streaming binaries over FxckMcp Shell); Gemini Task chats only add native local folder access alongside FxckMcp for ad-hoc folders outside the jail, visual PDF/image/Office QA, direct PC-to-Drive binary transfers, and offline fallback staging of `.sync_staging/ANTIGRAVITY_CONTEXT.md`. Antigravity retains heavy local builds, Python/GIS/Gnuplot execution, Word XML/OMML/Zotero builds, PowerPoint COM QA, automated Drive API overwrites/trashing, `Build_Tracker`/`Project_Resources` updates, and Git commits.
- **Formatting & Ordering:** Keep `trigger:` on Line 1 of the YAML frontmatter (`---` on line 0, `trigger: always_on` on line 1) and use zero em-dashes or en-dashes.
- **Release Doc & Version Parity:** Every version bump must update all manifests (`plugin.json`, `.claude-plugin/plugin.json`, `ui/package.json`, `scripts/study_panel_mcp.py`) AND all user-facing release docs (`README.md`, `CHANGELOG.md`, `docs/USER_GUIDE.md`, `install.sh`, `extensions/claude-code/CLAUDE.md`, and `deliverables/PROJECT_RESOURCES.md`) to reflect the new version and features in Joan's voice (`match-my-writing-style`: concrete student outcomes, zero em/en dashes, zero AI filler) before presenting the release for review or push.
- **Post-Push CI Verification:** After every `git push` to `main`, check the triggered GitHub Actions run (`gh run list --limit 1` / `gh run view`) and report whether the 3-OS matrix (`ubuntu-latest`, `macos-latest`, `windows-latest`) passed or failed.
- **GitHub Release Install Commands:** Every GitHub Release (`gh release create` / `gh release edit`) and `README.md` must include copy-ready **Update / Reinstall** commands pinned to the release tag for Windows PowerShell (`irm https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/<tag>/install.ps1 | iex`) and macOS/Linux (`curl -fsSL https://raw.githubusercontent.com/Pyranpu/brightspace-study-sync/<tag>/install.sh | bash -s -- --ref <tag>`).
