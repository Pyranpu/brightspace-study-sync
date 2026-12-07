Check `.docx` formatting edits without altering teammate wording:

1. Run:
   `python ~/.gemini/config/plugins/brightspace-study-sync/scripts/diff_docx.py "<original.docx>" "<revised.docx>" --html-out notes/diff_report.html`
2. Report exact paragraph change counts (`Unchanged`, `Modified`, `Added`, `Removed`).
3. If `Modified`, `Added`, or `Removed` is nonzero during a format-only pass, revert those wording changes before finalizing.
