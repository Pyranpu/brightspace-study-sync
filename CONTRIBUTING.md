# Contributing to Brightspace Study Sync

Thank you for contributing to `brightspace-study-sync`. The repository is organized on `v0.7.3` into a lean **Core** plus declarative **Extensions** so contributors can add integrations and study tools without modifying core scripts.

## Core Principles

1. **Zero runtime dependencies**: Python code under `scripts/` and `extensions/*/scripts/` must use the Python 3.10+ standard library only. Guard optional libraries (`python-docx`, `pymupdf`) lazily with clear install messages.
2. **Pre-bundled MCP App UI**: `ui/dist/panel.html` is committed so end users do not need Node.js at runtime. Keep it under 1 MiB with zero external `http://` or `https://` `<script>` or `<link>` tags, and never commit `ui/node_modules/`.
3. **Cross-platform compatibility**: Support Windows, macOS, and Linux paths cleanly (sanitize Windows-reserved filenames and invalid characters in `course_sync.py`, use binary stdio framing in `study_panel_mcp.py`, and guard cp1252 console encoding).
4. **Academic integrity and privacy**:
   - Never scrape or queue graded quizzes, exams, surveys, or active timed assessments.
   - Never commit course PDFs, slides, `.docx` files, session cookies, tokens, student IDs, personal emails, or institution-specific branding.
   - Never add shadow-library URLs or default chains (`paper_fetch.SCI_SOURCE_CHAIN` must remain `()`).
5. **Prose style**: Keep docs, UI copy, and code comments concise and direct. Do not use em dashes or en dashes as clause separators.

## Repository Architecture (Core vs. Extensions)

- **Core (`scripts/`):** `course_sync.py`, `study_panel_mcp.py`, `extension_registry.py`, `workspace_detect.py`, `strictness.py`, `instructions_builder.py`, `ui_style.py`, `mcp_detect.py`, `methodology_log.py`, `claude_hooks.py`.
- **Extensions (`extensions/<id>/`):** `claude-code`, `research`, `anki`, `study-compilers`, `notion-hub`, `style-linter`, `dev-pipeline` (default disabled), plus copy-paste starter `extensions/_template/`.
- **Legacy v0.7.3 Shims (`scripts/`):** Thin `importlib` shims for `paper_fetch.py`, `research_pipeline.py`, `zotero_sync.py`, `anki_sync.py`, `compile_study_guide.py`, `pdf_slide_indexer.py`, `diff_docx.py`, `style_linter.py`, `pipeline_sync.py`, and `gemini_refine.py`. Planned removal in `v1.0.0`.
- **Rule of thumb:** New study workflows, exporters, compilers, or external app integrations belong in a new extension under `extensions/<id>/` (or a standalone repo implementing `extension.json`), not inside `course_sync.py`. See [docs/EXTENSIONS.md](docs/EXTENSIONS.md).

## Running Validation & Tests

Run all checks from the repository root before opening a PR:

```bash
# 1. Validate every extension manifest (plus the contributor template)
python scripts/extension_registry.py validate-all
python scripts/extension_registry.py validate extensions/_template

# 2. Run core and extension Python unittest suites
python -m unittest discover -s tests -v
python -c "import glob, subprocess, sys; codes = [subprocess.call([sys.executable, '-m', 'unittest', 'discover', '-s', d, '-v']) for d in sorted(glob.glob('extensions/*/tests'))]; sys.exit(1 if any(codes) else 0)"

# 3. Run UI smoke tests
node --test ui/test/panel.test.mjs
```

## Rebuilding the Study Sources UI Bundle

If you edit files in `ui/src/`:

```bash
cd ui
npm install
npm run build
```

Before committing, verify:
- `ui/dist/panel.html` exists and is under 1 MiB.
- `ui/dist/panel.html` contains zero external `http://` or `https://` `<script>` or `<link>` references.
- `ui/node_modules/` remains ignored by `.gitignore`.

## Local Windows Plugin Testing

Antigravity's plugin scanner skips Windows directory junctions (`mklink /J`). When testing edits from a separate working checkout on Windows, copy into the plugins folder (excluding `.git` and `ui/node_modules`):

```powershell
robocopy "." "$HOME\.gemini\config\plugins\brightspace-study-sync" /MIR /XD ".git" "node_modules" "__pycache__" ".pytest_cache"
```
