# Study Compilers & Visual QA (`study-compilers`)

First-party Brightspace Study Sync extension (version `0.7.3`) packaging the study guide OMML compiler, PyMuPDF lecture slide indexer, `.docx` paragraph diff tool, page whitespace visual QA script, and interactive Excel walkthrough skill.

Pure Python 3.10+ standard library by default. All third-party packages are optional and lazily imported with actionable installation hints.

## Declared CLI Commands

Run directly from this extension directory or through the extension registry:

```powershell
python scripts/extension_registry.py run study-compilers compile-study-guide -- --help
python scripts/extension_registry.py run study-compilers pdf-slide-indexer -- --help
python scripts/extension_registry.py run study-compilers diff-docx -- --help
python scripts/extension_registry.py run study-compilers docx-visual-qa -- --help
```

### 1. `compile-study-guide` (`scripts/compile_study_guide.py`)
- `compile --input <notes.md|json> [--layout standard|anki_paper] [--manifest <asset_manifest.json>] [--docx <out.docx>] [--json-out <report.json>]`
- `pass2-patch --input <notes.md> [--manifest <asset_manifest.json>] [--threshold 0.80] [--output <patch.json>]`
- `cheat-sheet --course <CODE> --input <sections.json> [--mode digital|print_default|print_standalone] [--output-dir <dir>] [--compile-pdf] [--skip-lint]`
- `lint --input <file>`

### 2. `pdf-slide-indexer` (`scripts/pdf_slide_indexer.py`)
- `--check-deps` to inspect optional PyMuPDF and RapidOCR availability.
- `--input <slides.pdf> [--output-dir slide_assets] [--manifest <asset_manifest.json>] [--dpi 150] [--no-ocr]`

### 3. `diff-docx` (`scripts/diff_docx.py`)
- `<original.docx> <revised.docx> [--html-out <report.html>] [--fail-on-diff]`

### 4. `docx-visual-qa` (`scripts/check_docx_visual_qa.py`)
- `--input <file.docx|file.pdf> [--out-dir <dir>] [--dpi 200] [--columns 1|2] [--max-trailing-gap 20.0] [--max-col-imbalance 15.0] [--strict]`

## Optional Dependencies

| Package | Used By | Purpose | Install Hint |
| --- | --- | --- | --- |
| `python-docx` | `compile_study_guide.py` | Writing `.docx` output in `compile_to_docx()` | `pip install python-docx` |
| `pymupdf` (`fitz`) | `pdf_slide_indexer.py`, `check_docx_visual_qa.py` | PDF parsing, figure extraction, and PNG rendering | `pip install "pymupdf>=1.24.0"` |
| `rapidocr_onnxruntime` | `pdf_slide_indexer.py` | Selective OCR fallback for low-text slides/figures | `pip install rapidocr_onnxruntime` |
| `bm25s`, `fastembed` | `compile_study_guide.py` | Optional local CPU hybrid retrieval (stdlib fallback built in) | `pip install bm25s fastembed` |
| `pywin32` | `check_docx_visual_qa.py` | Windows Word COM `.docx` to `.pdf` export (PDF input needs only PyMuPDF) | `pip install pywin32` |

Note: `check_docx_visual_qa.py` in this extension guards `import pymupdf` lazily so `--help` and module imports work without PyMuPDF installed.

## Skills

- `skills/interactive-excel-walkthrough/SKILL.md`: Guidance for synchronized before-and-after interactive Excel walkthrough workbook pairs (`.xlsx`).

## Migration Map (v0.7.3)

| Legacy Root Path | Extension Canonical Path | Status in v0.7.3 |
| --- | --- | --- |
| `scripts/compile_study_guide.py` | `extensions/study-compilers/scripts/compile_study_guide.py` | Moved; root path is a compatibility shim (planned removal in v1.0.0) |
| `scripts/pdf_slide_indexer.py` | `extensions/study-compilers/scripts/pdf_slide_indexer.py` | Moved; root path is a compatibility shim (planned removal in v1.0.0) |
| `scripts/diff_docx.py` | `extensions/study-compilers/scripts/diff_docx.py` | Moved; root path is a compatibility shim (planned removal in v1.0.0) |
| `skills/study-sets/scripts/check_docx_visual_qa.py` | `extensions/study-compilers/scripts/check_docx_visual_qa.py` | Copied; legacy root path preserved during v0.7.3 transition |
| `skills/interactive-excel-walkthrough/SKILL.md` | `extensions/study-compilers/skills/interactive-excel-walkthrough/SKILL.md` | Copied; legacy root path preserved during v0.7.3 transition |

## School-Specific Audit Debt (Tracked for v0.8 / v1.0)

- **`lint_uottawa_exam_compliance` in `scripts/compile_study_guide.py`:** Exam cheat-sheet rules (`_WORKED_EXAMPLE_RE`, `_PAST_EXAM_TAG_RE`, `_DIAGRAM_NUMERIC_RE`, `_FS_PAGE_TAG_RE`), error messages referencing uOttawa Cheat Sheets, and the CLI `lint` description are currently hardcoded for uOttawa. Target v0.8/v1.0 to generalize this into an institution-neutral compliance profile loaded from workspace or course config.
- **Hardcoded visual theme tokens in `generate_cheat_sheet()`:** Default Garnet hex (`#8F001A`) and `BSS-030` geometry defaults are embedded in `scripts/compile_study_guide.py` instead of reading from a course style card or theme config.

## Additional Audit Findings (Ponytail Review)

- **Error handling:** `generate_cheat_sheet()` does not catch `subprocess.TimeoutExpired` or `OSError` when invoking `pdflatex`/`xelatex`. `pdf_slide_indexer.py` swallows broad `Exception` during OCR and vector clustering. `check_docx_visual_qa.py` swallows cleanup errors in Word COM teardown and should emit an actionable Windows-only message if `win32com.client` is missing. `diff_docx.py` raises raw `zipfile.BadZipFile` / `ET.ParseError` on corrupted `.docx` archives.
- **Dead / redundant code:** `compile_study_guide.py` lines 265-269 contain a redundant `i -= 1; if ch == "_": i += 1 else: i += 1` no-op; `fill_pct = 0` and border widths are duplicated in both `mode == "digital"` and landscape branches. `diff_docx.py` has an unused `import sys`. `pdf_slide_indexer.py` line 245 has a redundant `or total_pages == 0` check and hardcodes `"target_deliverable": "Cheat Sheet"`.
- **Multi-slot paragraphs:** `compile_study_guide.py` `parse_study_notes()` records only the first `SOURCE_IMAGE_N` match per paragraph block.
- **Performance:** `check_docx_visual_qa.py` `analyze_page_pixmap()` iterates pixels in pure Python, which can be slow on high-DPI multi-page PDFs.
