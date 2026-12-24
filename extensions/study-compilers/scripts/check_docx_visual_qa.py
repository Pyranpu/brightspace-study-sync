"""Automated Word COM PDF export and PyMuPDF PNG visual/whitespace QA."""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from typing import Any


def _require_pymupdf() -> Any:
    """Lazy-import PyMuPDF so --help and module import work without optional deps."""
    try:
        import pymupdf  # type: ignore[import-not-found]

        return pymupdf
    except ImportError as exc:
        raise RuntimeError(
            'PyMuPDF is required for PDF visual QA. Install it with: pip install "pymupdf>=1.24.0"'
        ) from exc


def export_docx_to_pdf(docx_path: str, pdf_path: str) -> None:
    """Export a DOCX to PDF via Word COM without updating fields or saving."""
    try:
        import win32com.client  # lazy import so PDF-only runs do not require Word COM
    except ImportError as exc:
        raise RuntimeError(
            "Word COM export requires Windows and pywin32 (win32com.client). "
            "Export the .docx to PDF first and pass the pre-exported .pdf to this script."
        ) from exc

    word = None
    doc = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        doc = word.Documents.Open(
            os.path.abspath(docx_path),
            ReadOnly=True,
            AddToRecentFiles=False,
        )
        # ExportFormat=17 (wdExportFormatPDF); never trigger Fields.Update()
        doc.ExportAsFixedFormat(
            OutputFileName=os.path.abspath(pdf_path),
            ExportFormat=17,
            OpenAfterExport=False,
            OptimizeFor=0,
        )
    finally:
        if doc is not None:
            try:
                doc.Close(SaveChanges=False)
            except Exception:
                pass
        if word is not None:
            try:
                word.Quit(SaveChanges=False)
            except Exception:
                pass


def analyze_page_pixmap(page: Any, columns: int) -> dict:
    """Measure content-box whitespace, trailing gap, and optional 2-column balance."""
    pymupdf = _require_pymupdf()
    pix = page.get_pixmap(matrix=pymupdf.Matrix(1.0, 1.0), alpha=False)
    w, h, n = pix.width, pix.height, pix.n
    samples = memoryview(pix.samples)

    y0, y1 = int(h * 0.07), int(h * 0.93)
    x0, x1 = int(w * 0.07), int(w * 0.93)
    bh = max(1, y1 - y0)
    bw = max(1, x1 - x0)
    left_end = x0 + int(bw * 0.48)
    right_start = x0 + int(bw * 0.52)

    ink_pixels = 0
    total_pixels = bh * bw
    last_ink_row = -1
    left_ink_rows = 0
    right_ink_rows = 0

    for y in range(y0, y1):
        row_offset = y * w * n
        row_has_ink = False
        left_has_ink = False
        right_has_ink = False
        for x in range(x0, x1):
            idx = row_offset + x * n
            if samples[idx] < 248 or samples[idx + 1] < 248 or samples[idx + 2] < 248:
                ink_pixels += 1
                row_has_ink = True
                if x < left_end:
                    left_has_ink = True
                elif x >= right_start:
                    right_has_ink = True
        if row_has_ink:
            last_ink_row = y - y0
        if left_has_ink:
            left_ink_rows += 1
        if right_has_ink:
            right_ink_rows += 1

    whitespace_pct = (1.0 - (ink_pixels / total_pixels)) * 100.0
    trailing_gap_pct = 100.0 if last_ink_row < 0 else ((bh - 1 - last_ink_row) / bh) * 100.0

    result = {
        "whitespace_pct": whitespace_pct,
        "trailing_gap_pct": trailing_gap_pct,
        "left_fill_pct": None,
        "right_fill_pct": None,
        "col_imbalance_pct": None,
    }
    if columns == 2:
        left_fill = (left_ink_rows / bh) * 100.0
        right_fill = (right_ink_rows / bh) * 100.0
        result["left_fill_pct"] = left_fill
        result["right_fill_pct"] = right_fill
        result["col_imbalance_pct"] = abs(left_fill - right_fill)

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Render DOCX/PDF pages to PNG and audit whitespace.")
    parser.add_argument("--input", required=True, help="Path to .docx or .pdf file.")
    parser.add_argument("--out-dir", default=None, help="Output directory for page_XX.png files.")
    parser.add_argument("--dpi", type=int, default=200, help="PNG render DPI (default: 200).")
    parser.add_argument("--columns", type=int, choices=[1, 2], default=2, help="Layout columns (1 or 2).")
    parser.add_argument("--max-trailing-gap", type=float, default=20.0, help="Warn if trailing gap exceeds percent.")
    parser.add_argument("--max-col-imbalance", type=float, default=15.0, help="Warn if 2-col fill diff exceeds percent.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any page emits WARN.")
    args = parser.parse_args()

    input_path = os.path.abspath(args.input)
    if not os.path.isfile(input_path):
        print(f"ERROR: Input file not found: {input_path}", file=sys.stderr)
        return 1

    out_dir = os.path.abspath(args.out_dir) if args.out_dir else os.path.join(os.path.dirname(input_path), "visual_qa")
    os.makedirs(out_dir, exist_ok=True)

    ext = os.path.splitext(input_path)[1].lower()
    tmp_dir = None
    try:
        try:
            pymupdf = _require_pymupdf()
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        if ext == ".docx":
            tmp_dir = tempfile.mkdtemp(prefix="docx_qa_")
            pdf_path = os.path.join(tmp_dir, os.path.splitext(os.path.basename(input_path))[0] + ".pdf")
            export_docx_to_pdf(input_path, pdf_path)
        elif ext == ".pdf":
            pdf_path = input_path
        else:
            print(f"ERROR: Unsupported file extension '{ext}'. Expected .docx or .pdf.", file=sys.stderr)
            return 1

        pdf = pymupdf.open(pdf_path)
        rows = []
        warn_count = 0
        try:
            zoom = args.dpi / 72.0
            mat = pymupdf.Matrix(zoom, zoom)
            for idx, page in enumerate(pdf, start=1):
                png_path = os.path.join(out_dir, f"page_{idx:02d}.png")
                pix = page.get_pixmap(matrix=mat, alpha=False)
                pix.save(png_path)
                metrics = analyze_page_pixmap(page, args.columns)

                reasons = []
                if metrics["trailing_gap_pct"] > args.max_trailing_gap:
                    reasons.append(f"trailing_gap>{args.max_trailing_gap:.0f}%")
                if args.columns == 2 and metrics["col_imbalance_pct"] > args.max_col_imbalance:
                    reasons.append(f"col_imbalance>{args.max_col_imbalance:.0f}%")
                status = "WARN (" + ", ".join(reasons) + ")" if reasons else "OK"
                if reasons:
                    warn_count += 1

                rows.append((idx, metrics, status))
        finally:
            pdf.close()

        print(f"Visual QA Output: {out_dir} ({len(rows)} pages, {args.dpi} DPI, columns={args.columns})")
        if args.columns == 2:
            print("| Page | Whitespace % | Trailing Gap % | Left Fill % | Right Fill % | Col Imbalance % | Status |")
            print("| --- | ---: | ---: | ---: | ---: | ---: | --- |")
            for idx, m, status in rows:
                print(
                    f"| {idx} | {m['whitespace_pct']:.1f}% | {m['trailing_gap_pct']:.1f}% | "
                    f"{m['left_fill_pct']:.1f}% | {m['right_fill_pct']:.1f}% | {m['col_imbalance_pct']:.1f}% | {status} |"
                )
        else:
            print("| Page | Whitespace % | Trailing Gap % | Status |")
            print("| --- | ---: | ---: | --- |")
            for idx, m, status in rows:
                print(f"| {idx} | {m['whitespace_pct']:.1f}% | {m['trailing_gap_pct']:.1f}% | {status} |")

        if args.strict and warn_count > 0:
            return 2
        return 0
    finally:
        if tmp_dir and os.path.isdir(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
