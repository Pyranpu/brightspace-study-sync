# Transparent Style Linter Extension

First-party Brightspace Study Sync (`v0.7.3`) extension providing pure-stdlib Markdown and LaTeX style checks, personal/course `voice_card.md` loading, and quote-locked Style-Fix prompt generation.

## Contents

- `extension.json`: Declarative `schema_version: "1.0"` manifest (`tier: "first_party"`, `category: "study"`, `default_enabled: true`).
- `scripts/style_linter.py`: Canonical linter implementation, `mcp_lint_style()` handler, and CLI entrypoint.
- `tests/test_style_linter_extension.py`: Extension manifest, MCP tool dispatch, CLI, and shim parity tests.

## CLI Usage

Via the extension registry:

```bash
python scripts/extension_registry.py run style-linter style-lint -- --input draft.tex --json
```

Or directly:

```bash
python extensions/style-linter/scripts/style_linter.py --input draft.tex --course-dir "<course_dir>" --json
```

## MCP Tool

- Tool name: `ext_style_lint`
- Handler: `scripts/style_linter.py::mcp_lint_style`
- Accepts either `text` (inline draft) or `file_path` (local `.md`/`.tex` file), plus optional `course_dir`, `voice_card_path`, and `source_name`.

## LaTeX Hardening (BSS-049)

Both `lint_style()` and `_strip_non_prose_for_sentences()` share `_sanitize_lines()` so line numbers stay accurate and non-prose LaTeX constructs do not trigger false positives:

- Strips unescaped `%` line comments while preserving escaped `\%` (and handling `\\%` as a line break followed by a comment).
- Strips `\cite{...}`, `\citep{...}`, `\citet{...}`, `\ref{...}`, `\eqref{...}`, `\label{...}`, and `\pageref{...}` (including optional `[...]` citation notes).
- Skips `equation`, `equation*`, `align`, `align*`, `verbatim`, `lstlisting`, and `tikzpicture` environments across both single-line and multi-line blocks.
- Unwraps inline formatting commands (`\textbf{...}`, `\textit{...}`, `\emph{...}`, `\underline{...}`) including nested forms so real prose inside them is still checked cleanly.
- Preserves original 1-based line numbers and original source-line quotes for flagged findings.

## Voice Card Precedence

1. Explicit `voice_card_path` argument.
2. `<course_dir>/style-guides/voice_card.md`.
3. `<repo_root>/.brightspace-sync/voice_card.md` (located by walking upward to `plugin.json`).
4. `~/.brightspace-study-sync/voice_card.md`.
5. School-neutral default profile.

## Compatibility Shim (v0.7.3)

`scripts/style_linter.py` is kept as a thin compatibility shim forwarding imports and CLI calls to `extensions/style-linter/scripts/style_linter.py`. Planned removal: `v1.0.0`.
