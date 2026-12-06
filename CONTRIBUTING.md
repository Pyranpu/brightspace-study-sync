# Contributing to Brightspace Study Sync

Thank you for contributing to `brightspace-study-sync`. Please follow these norms when submitting changes.

## Core Principles

1. **Zero runtime dependencies**: All Python files under `scripts/` (`course_sync.py`, `study_panel_mcp.py`, `diff_docx.py`) must use the Python 3 standard library only. Do not require `pip install` for end users.
2. **Pre-bundled MCP App UI**: `ui/dist/panel.html` is committed so users do not need Node.js at runtime. Never commit `ui/node_modules/`.
3. **Cross-platform compatibility**: Support Windows, macOS, and Linux paths cleanly (sanitize Windows-reserved filenames and invalid characters in `course_sync.py`, use binary stdio framing in `study_panel_mcp.py`).
4. **Academic integrity and privacy**:
   - Never scrape or queue graded quizzes, exams, surveys, or active timed assessments.
   - Never commit course PDFs, slides, `.docx` files, session cookies, tokens, student IDs, personal emails, or institution-specific branding.
5. **Prose style**: Keep documentation concise and direct. Do not use em dashes in docs, UI strings, or code comments.

## Running Tests

Run the full Python `unittest` suite from the repository root:

```bash
python -m unittest discover -s tests -v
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
