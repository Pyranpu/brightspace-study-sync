#!/usr/bin/env python3
"""PyMuPDF 2.0 lecture slide indexer with 2-up splitting, dual-lane figure extraction, and JSON asset manifest export."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any, Iterable, Sequence

BBox = tuple[float, float, float, float]

PYMUPDF_INSTALL_HINT = 'pip install "pymupdf>=1.24.0"'
RAPIDOCR_INSTALL_HINT = "pip install rapidocr_onnxruntime"


@dataclass(frozen=True)
class DependencyStatus:
    """Availability status for optional PDF and OCR dependencies."""

    pymupdf_available: bool
    pymupdf_version: str | None
    rapidocr_available: bool
    install_hints: dict[str, str]


@dataclass(frozen=True)
class SlideRecord:
    """Structured metadata for a single logical lecture slide."""

    slide_index: int
    page_number: int
    layout: str
    bbox: list[float]
    text: str
    ocr_text: str
    image_count: int
    vector_count: int
    needs_ocr: bool
    figure_ids: list[str]


@dataclass(frozen=True)
class FigureRecord:
    """Structured metadata for an extracted raster or vector figure."""

    figure_id: str
    slide_index: int
    page_number: int
    lane: str
    xref: int | None
    bbox: list[float]
    image_path: str
    width: int
    height: int
    ocr_text: str
    anki_occlusion_ready: bool


def check_dependencies() -> DependencyStatus:
    """Inspect availability of optional PyMuPDF and RapidOCR packages without failing."""
    pymupdf_spec = importlib.util.find_spec("pymupdf") or importlib.util.find_spec("fitz")
    pymupdf_version: str | None = None
    pymupdf_ok = pymupdf_spec is not None
    if pymupdf_ok:
        try:
            pymupdf_mod = _require_fitz()
            pymupdf_version = str(
                getattr(pymupdf_mod, "VersionBind", None)
                or getattr(pymupdf_mod, "__version__", "unknown")
            )
        except Exception:
            pymupdf_ok = False
            pymupdf_version = None

    rapidocr_ok = importlib.util.find_spec("rapidocr_onnxruntime") is not None
    hints: dict[str, str] = {}
    if not pymupdf_ok:
        hints["pymupdf"] = PYMUPDF_INSTALL_HINT
    if not rapidocr_ok:
        hints["rapidocr_onnxruntime"] = RAPIDOCR_INSTALL_HINT

    return DependencyStatus(
        pymupdf_available=pymupdf_ok,
        pymupdf_version=pymupdf_version,
        rapidocr_available=rapidocr_ok,
        install_hints=hints,
    )


def _require_fitz() -> Any:
    """Lazy-import PyMuPDF (`pymupdf` or `fitz`) with actionable pip installation guidance."""
    for mod_name in ("pymupdf", "fitz"):
        try:
            return __import__(mod_name)
        except ImportError:
            continue
    raise RuntimeError(
        f"PyMuPDF (pymupdf/fitz) is required for PDF indexing. Install it with: {PYMUPDF_INSTALL_HINT}"
    )


def _load_rapidocr_engine() -> Any | None:
    """Lazy-load RapidOCR engine if installed, returning None when absent."""
    if importlib.util.find_spec("rapidocr_onnxruntime") is None:
        return None
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore[import-not-found]

        return RapidOCR()
    except Exception:
        return None


def normalize_bbox(bbox: Sequence[float]) -> BBox:
    """Normalize a 4-element bounding box so x0 <= x1 and y0 <= y1."""
    if len(bbox) != 4:
        raise ValueError(f"Expected 4-element bbox, got {len(bbox)}")
    x0, y0, x1, y1 = (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def bbox_area(bbox: BBox) -> float:
    """Compute non-negative area of a bounding box."""
    x0, y0, x1, y1 = normalize_bbox(bbox)
    return max(0.0, x1 - x0) * max(0.0, y1 - y0)


def bbox_intersection_area(a: BBox, b: BBox) -> float:
    """Compute intersection area between two bounding boxes."""
    ax0, ay0, ax1, ay1 = normalize_bbox(a)
    bx0, by0, bx1, by1 = normalize_bbox(b)
    ix0 = max(ax0, bx0)
    iy0 = max(ay0, by0)
    ix1 = min(ax1, bx1)
    iy1 = min(ay1, by1)
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    return (ix1 - ix0) * (iy1 - iy0)


def _has_spanning_block(
    content_bboxes: Sequence[BBox],
    split_pos: float,
    axis: str,
    margin: float = 12.0,
) -> bool:
    """Return True if a substantial content block crosses a proposed split line."""
    for raw in content_bboxes:
        x0, y0, x1, y1 = normalize_bbox(raw)
        if axis == "y":
            if y0 < split_pos - margin and y1 > split_pos + margin and (y1 - y0) > margin * 3:
                return True
        else:
            if x0 < split_pos - margin and x1 > split_pos + margin and (x1 - x0) > margin * 3:
                return True
    return False


def detect_2up_layout(
    page_rect: Sequence[float],
    content_bboxes: Sequence[Sequence[float]] | None = None,
) -> str:
    """Detect whether a PDF page is 'single', 'vertical_2up' (stacked), or 'horizontal_2up'."""
    x0, y0, x1, y1 = normalize_bbox(page_rect)
    width = x1 - x0
    height = y1 - y0
    if width <= 0 or height <= 0:
        return "single"

    norm_content = [normalize_bbox(b) for b in content_bboxes] if content_bboxes else []

    # Portrait page with two stacked landscape slides (e.g., US Letter or A4 2-up handout).
    if height > width * 1.15:
        half_aspect = width / (height / 2.0)
        if half_aspect >= 1.15:
            mid_y = y0 + height / 2.0
            if not norm_content or not _has_spanning_block(norm_content, mid_y, axis="y"):
                return "vertical_2up"

    # Wide landscape page with two side-by-side slides (never trigger on standard 16:9).
    if width >= height * 2.1:
        mid_x = x0 + width / 2.0
        if not norm_content or not _has_spanning_block(norm_content, mid_x, axis="x"):
            return "horizontal_2up"

    return "single"


def split_page_into_slide_rects(
    page_rect: Sequence[float],
    content_bboxes: Sequence[Sequence[float]] | None = None,
    force_layout: str | None = None,
) -> list[BBox]:
    """Return ordered logical slide bounding boxes (x0, y0, x1, y1) for a page."""
    x0, y0, x1, y1 = normalize_bbox(page_rect)
    layout = force_layout or detect_2up_layout((x0, y0, x1, y1), content_bboxes=content_bboxes)

    if layout == "vertical_2up":
        mid_y = y0 + (y1 - y0) / 2.0
        return [(x0, y0, x1, mid_y), (x0, mid_y, x1, y1)]
    if layout == "horizontal_2up":
        mid_x = x0 + (x1 - x0) / 2.0
        return [(x0, y0, mid_x, y1), (mid_x, y0, x1, y1)]
    return [(x0, y0, x1, y1)]


def assign_bbox_to_slide(bbox: Sequence[float], slide_rects: Sequence[Sequence[float]]) -> int:
    """Return the 0-based index of the slide rect with maximum overlap or nearest center."""
    if not slide_rects:
        return 0
    target = normalize_bbox(bbox)
    norm_slides = [normalize_bbox(s) for s in slide_rects]

    overlaps = [bbox_intersection_area(target, s) for s in norm_slides]
    best_overlap = max(overlaps)
    if best_overlap > 0.0:
        return overlaps.index(best_overlap)

    cx = (target[0] + target[2]) / 2.0
    cy = (target[1] + target[3]) / 2.0
    best_idx = 0
    best_dist = float("inf")
    for idx, (sx0, sy0, sx1, sy1) in enumerate(norm_slides):
        scx = (sx0 + sx1) / 2.0
        scy = (sy0 + sy1) / 2.0
        dist = (cx - scx) ** 2 + (cy - scy) ** 2
        if dist < best_dist:
            best_dist = dist
            best_idx = idx
    return best_idx


def filter_recurring_xrefs(
    page_xrefs: Sequence[Iterable[int]],
    min_pages: int = 3,
    ratio_threshold: float = 0.5,
) -> set[int]:
    """Identify recurring image xrefs (e.g., university logos/watermarks) across pages."""
    total_pages = len(page_xrefs)
    if total_pages < min_pages or total_pages == 0:
        return set()

    counts: Counter[int] = Counter()
    for xrefs in page_xrefs:
        for xref in set(int(x) for x in xrefs):
            counts[xref] += 1

    recurring: set[int] = set()
    for xref, count in counts.items():
        if count >= min_pages and (count / total_pages) >= ratio_threshold:
            recurring.add(xref)
    return recurring


def reconstruct_rgba_bytes(
    rgb_bytes: bytes,
    smask_bytes: bytes,
    width: int,
    height: int,
) -> bytes:
    """Composite raw RGB bytes and 8-bit soft-mask alpha bytes into RGBA bytes."""
    pixel_count = width * height
    expected_rgb = pixel_count * 3
    if len(rgb_bytes) != expected_rgb:
        raise ValueError(f"Expected {expected_rgb} RGB bytes, got {len(rgb_bytes)}")
    if len(smask_bytes) != pixel_count:
        raise ValueError(f"Expected {pixel_count} smask bytes, got {len(smask_bytes)}")

    out = bytearray(pixel_count * 4)
    for i in range(pixel_count):
        r_idx = i * 3
        o_idx = i * 4
        out[o_idx] = rgb_bytes[r_idx]
        out[o_idx + 1] = rgb_bytes[r_idx + 1]
        out[o_idx + 2] = rgb_bytes[r_idx + 2]
        out[o_idx + 3] = smask_bytes[i]
    return bytes(out)


def merge_overlapping_bboxes(
    bboxes: Sequence[Sequence[float]],
    padding: float = 6.0,
) -> list[BBox]:
    """Merge overlapping or nearby bounding boxes into non-overlapping union boxes."""
    if not bboxes:
        return []
    boxes = [normalize_bbox(b) for b in bboxes]

    changed = True
    while changed:
        changed = False
        merged: list[BBox] = []
        used = [False] * len(boxes)
        for i in range(len(boxes)):
            if used[i]:
                continue
            cur = boxes[i]
            used[i] = True
            for j in range(i + 1, len(boxes)):
                if used[j]:
                    continue
                other = boxes[j]
                if (
                    cur[0] - padding <= other[2]
                    and cur[2] + padding >= other[0]
                    and cur[1] - padding <= other[3]
                    and cur[3] + padding >= other[1]
                ):
                    cur = (
                        min(cur[0], other[0]),
                        min(cur[1], other[1]),
                        max(cur[2], other[2]),
                        max(cur[3], other[3]),
                    )
                    used[j] = True
                    changed = True
            merged.append(cur)
        boxes = merged

    boxes.sort(key=lambda b: (round(b[1], 2), round(b[0], 2)))
    return boxes


def filter_vector_bboxes(
    bboxes: Sequence[Sequence[float]],
    page_rect: Sequence[float],
    min_width: float = 36.0,
    min_height: float = 36.0,
    min_area_ratio: float = 0.004,
    max_area_ratio: float = 0.92,
) -> list[BBox]:
    """Filter out hairline rules, tiny icons, and full-page background rectangles."""
    page_area = bbox_area(normalize_bbox(page_rect))
    if page_area <= 0.0:
        return []

    kept: list[BBox] = []
    for raw in bboxes:
        box = normalize_bbox(raw)
        w = box[2] - box[0]
        h = box[3] - box[1]
        if w < min_width or h < min_height:
            continue
        ratio = (w * h) / page_area
        if ratio < min_area_ratio or ratio > max_area_ratio:
            continue
        kept.append(box)
    return kept


def should_run_ocr(
    text_len: int,
    image_count: int,
    min_text_len: int = 80,
) -> bool:
    """Return True when a slide or figure has low embedded text and warrants OCR fallback."""
    if text_len <= 0:
        return True
    return text_len < min_text_len and image_count > 0


def _run_rapidocr_on_image(ocr_engine: Any, image_path: Path) -> str:
    """Run RapidOCR on a saved PNG file and return joined text lines."""
    if ocr_engine is None or not image_path.exists():
        return ""
    try:
        result, _ = ocr_engine(str(image_path))
    except Exception:
        return ""
    if not result:
        return ""
    lines = [str(item[1]).strip() for item in result if len(item) >= 2 and str(item[1]).strip()]
    return "\n".join(lines)


def _save_raster_image_with_smask(
    fitz: Any,
    doc: Any,
    xref: int,
    smask: int,
    out_path: Path,
) -> tuple[int, int]:
    """Extract a raster image xref, reconstructing RGBA when a soft mask is present."""
    base_pix = fitz.Pixmap(doc, xref)
    try:
        if smask > 0:
            mask_pix = fitz.Pixmap(doc, smask)
            try:
                if base_pix.n - base_pix.alpha != 3 or base_pix.alpha:
                    rgb_pix = fitz.Pixmap(fitz.csRGB, base_pix)
                else:
                    rgb_pix = base_pix

                if mask_pix.n != 1:
                    gray_mask = fitz.Pixmap(fitz.csGRAY, mask_pix)
                else:
                    gray_mask = mask_pix

                if rgb_pix.width == gray_mask.width and rgb_pix.height == gray_mask.height:
                    rgba_bytes = reconstruct_rgba_bytes(
                        rgb_pix.samples,
                        gray_mask.samples,
                        rgb_pix.width,
                        rgb_pix.height,
                    )
                    rgba_pix = fitz.Pixmap(fitz.csRGB, rgb_pix.width, rgb_pix.height, rgba_bytes, True)
                    try:
                        rgba_pix.save(str(out_path))
                        return rgba_pix.width, rgba_pix.height
                    finally:
                        rgba_pix = None
                else:
                    rgb_pix.save(str(out_path))
                    return rgb_pix.width, rgb_pix.height
            finally:
                mask_pix = None
        else:
            if base_pix.colorspace is not None and base_pix.colorspace.n > 3 and not base_pix.alpha:
                rgb_pix = fitz.Pixmap(fitz.csRGB, base_pix)
                rgb_pix.save(str(out_path))
                return rgb_pix.width, rgb_pix.height
            base_pix.save(str(out_path))
            return base_pix.width, base_pix.height
    finally:
        base_pix = None


def _extract_page_vector_clusters(page: Any, fitz: Any) -> list[BBox]:
    """Extract clustered vector drawing bounding boxes using PyMuPDF cluster_drawings()."""
    if hasattr(page, "cluster_drawings"):
        try:
            rects = page.cluster_drawings()
            return [(float(r.x0), float(r.y0), float(r.x1), float(r.y1)) for r in rects]
        except Exception:
            pass
    try:
        drawings = page.get_drawings()
        return [
            (float(d["rect"].x0), float(d["rect"].y0), float(d["rect"].x1), float(d["rect"].y1))
            for d in drawings
            if "rect" in d
        ]
    except Exception:
        return []


def index_pdf_slides(
    input_pdf: Path,
    output_dir: Path,
    manifest_path: Path | None = None,
    dpi: int = 150,
    enable_ocr: bool = True,
) -> dict[str, Any]:
    """Index a lecture slide PDF into logical slides, extracted figures, and a JSON manifest."""
    fitz = _require_fitz()
    pdf_path = Path(input_pdf).resolve()
    if not pdf_path.exists():
        raise FileNotFoundError(f"Input PDF not found: {pdf_path}")

    out_dir = Path(output_dir).resolve()
    figures_dir = out_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)
    resolved_manifest = Path(manifest_path).resolve() if manifest_path else (out_dir / "asset_manifest.json")

    ocr_engine = _load_rapidocr_engine() if enable_ocr else None

    doc = fitz.open(str(pdf_path))
    try:
        # First pass: collect image xrefs across all pages to filter recurring logos/watermarks.
        all_page_xrefs: list[list[int]] = []
        for page in doc:
            imgs = page.get_images(full=True)
            all_page_xrefs.append([int(img[0]) for img in imgs])
        recurring_xrefs = filter_recurring_xrefs(all_page_xrefs)

        slides: list[SlideRecord] = []
        figures: list[FigureRecord] = []
        slide_counter = 0
        figure_counter = 0

        for page_idx, page in enumerate(doc):
            page_number = page_idx + 1
            page_rect: BBox = (
                float(page.rect.x0),
                float(page.rect.y0),
                float(page.rect.x1),
                float(page.rect.y1),
            )

            raw_text_blocks = page.get_text("blocks")
            content_bboxes: list[BBox] = [
                (float(b[0]), float(b[1]), float(b[2]), float(b[3]))
                for b in raw_text_blocks
                if len(b) >= 4
            ]
            layout = detect_2up_layout(page_rect, content_bboxes=content_bboxes)
            slide_rects = split_page_into_slide_rects(page_rect, content_bboxes=content_bboxes, force_layout=layout)

            page_slide_indices: list[int] = []
            slide_texts: list[str] = []
            slide_img_counts: list[int] = [0] * len(slide_rects)
            slide_vec_counts: list[int] = [0] * len(slide_rects)
            slide_fig_ids: list[list[str]] = [[] for _ in slide_rects]

            for s_rect in slide_rects:
                clip = fitz.Rect(*s_rect)
                txt = str(page.get_text("text", clip=clip) or "").strip()
                slide_texts.append(txt)
                page_slide_indices.append(slide_counter)
                slide_counter += 1

            # Raster lane: extract non-recurring images with smask alpha reconstruction.
            for img_info in page.get_images(full=True):
                xref = int(img_info[0])
                smask = int(img_info[1])
                if xref in recurring_xrefs:
                    continue
                img_rects = page.get_image_rects(xref)
                if not img_rects:
                    continue
                for r in img_rects:
                    ibbox = normalize_bbox((float(r.x0), float(r.y0), float(r.x1), float(r.y1)))
                    local_s_idx = assign_bbox_to_slide(ibbox, slide_rects)
                    global_s_idx = page_slide_indices[local_s_idx]
                    slide_img_counts[local_s_idx] += 1

                    figure_counter += 1
                    fig_id = f"fig_{figure_counter:04d}"
                    fig_path = figures_dir / f"{fig_id}_p{page_number}_s{global_s_idx + 1}_raster.png"
                    width, height = _save_raster_image_with_smask(fitz, doc, xref, smask, fig_path)

                    fig_ocr = _run_rapidocr_on_image(ocr_engine, fig_path) if enable_ocr else ""
                    anki_ready = fig_path.exists() and width >= 64 and height >= 64
                    figures.append(
                        FigureRecord(
                            figure_id=fig_id,
                            slide_index=global_s_idx,
                            page_number=page_number,
                            lane="raster",
                            xref=xref,
                            bbox=[round(v, 2) for v in ibbox],
                            image_path=str(fig_path),
                            width=width,
                            height=height,
                            ocr_text=fig_ocr,
                            anki_occlusion_ready=anki_ready,
                        )
                    )
                    slide_fig_ids[local_s_idx].append(fig_id)

            # Vector lane: cluster drawings, filter noise, merge overlaps, and crop.
            raw_clusters = _extract_page_vector_clusters(page, fitz)
            filtered_clusters = filter_vector_bboxes(raw_clusters, page_rect)
            merged_clusters = merge_overlapping_bboxes(filtered_clusters)
            for vbbox in merged_clusters:
                local_s_idx = assign_bbox_to_slide(vbbox, slide_rects)
                global_s_idx = page_slide_indices[local_s_idx]
                slide_vec_counts[local_s_idx] += 1

                figure_counter += 1
                fig_id = f"fig_{figure_counter:04d}"
                fig_path = figures_dir / f"{fig_id}_p{page_number}_s{global_s_idx + 1}_vector.png"
                pix = page.get_pixmap(clip=fitz.Rect(*vbbox), dpi=dpi, alpha=False)
                try:
                    pix.save(str(fig_path))
                    width, height = int(pix.width), int(pix.height)
                finally:
                    pix = None

                fig_ocr = _run_rapidocr_on_image(ocr_engine, fig_path) if enable_ocr else ""
                anki_ready = fig_path.exists() and width >= 64 and height >= 64
                figures.append(
                    FigureRecord(
                        figure_id=fig_id,
                        slide_index=global_s_idx,
                        page_number=page_number,
                        lane="vector",
                        xref=None,
                        bbox=[round(v, 2) for v in vbbox],
                        image_path=str(fig_path),
                        width=width,
                        height=height,
                        ocr_text=fig_ocr,
                        anki_occlusion_ready=anki_ready,
                    )
                )
                slide_fig_ids[local_s_idx].append(fig_id)

            # Assemble logical slide records with selective RapidOCR fallback.
            for local_s_idx, s_rect in enumerate(slide_rects):
                global_s_idx = page_slide_indices[local_s_idx]
                txt = slide_texts[local_s_idx]
                img_cnt = slide_img_counts[local_s_idx]
                vec_cnt = slide_vec_counts[local_s_idx]
                needs_ocr = should_run_ocr(len(txt), img_cnt + vec_cnt)
                slide_ocr = ""
                if enable_ocr and needs_ocr and ocr_engine is not None:
                    tmp_slide_png = figures_dir / f"_tmp_slide_{global_s_idx + 1}.png"
                    spix = page.get_pixmap(clip=fitz.Rect(*s_rect), dpi=dpi, alpha=False)
                    try:
                        spix.save(str(tmp_slide_png))
                    finally:
                        spix = None
                    slide_ocr = _run_rapidocr_on_image(ocr_engine, tmp_slide_png)
                    tmp_slide_png.unlink(missing_ok=True)

                slides.append(
                    SlideRecord(
                        slide_index=global_s_idx,
                        page_number=page_number,
                        layout=layout,
                        bbox=[round(v, 2) for v in s_rect],
                        text=txt,
                        ocr_text=slide_ocr,
                        image_count=img_cnt,
                        vector_count=vec_cnt,
                        needs_ocr=needs_ocr,
                        figure_ids=slide_fig_ids[local_s_idx],
                    )
                )

        manifest: dict[str, Any] = {
            "schema_version": "1.0",
            "target_deliverable": "Cheat Sheet",
            "source_pdf": str(pdf_path),
            "output_dir": str(out_dir),
            "total_pages": len(doc),
            "total_slides": len(slides),
            "total_figures": len(figures),
            "filtered_recurring_xrefs": sorted(recurring_xrefs),
            "ocr_backend": "rapidocr_onnxruntime" if ocr_engine is not None else "unavailable",
            "slides": [asdict(s) for s in slides],
            "figures": [asdict(f) for f in figures],
        }
    finally:
        doc.close()

    resolved_manifest.parent.mkdir(parents=True, exist_ok=True)
    resolved_manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def build_arg_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for the PyMuPDF 2.0 slide indexer."""
    parser = argparse.ArgumentParser(
        description=(
            "Index lecture slide PDFs with 2-up splitting, dual-lane figure extraction, "
            "and JSON asset manifest export for Cheat Sheet compilation and Anki Image Occlusion."
        )
    )
    parser.add_argument("--input", type=Path, help="Path to the input lecture slide PDF.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("slide_assets"),
        help="Directory for extracted figure PNGs and default asset manifest.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Optional explicit output path for the JSON asset manifest.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=150,
        help="Render DPI for vector figure crops and OCR fallback (default: 150).",
    )
    parser.add_argument(
        "--no-ocr",
        action="store_true",
        help="Disable selective RapidOCR fallback even when rapidocr_onnxruntime is installed.",
    )
    parser.add_argument(
        "--check-deps",
        action="store_true",
        help="Check optional PyMuPDF and RapidOCR availability and exit.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for pdf_slide_indexer."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.check_deps:
        status = check_dependencies()
        print(json.dumps(asdict(status), indent=2))
        return 0

    if args.input is None:
        parser.error("--input is required unless --check-deps is specified.")

    try:
        manifest = index_pdf_slides(
            input_pdf=args.input,
            output_dir=args.output_dir,
            manifest_path=args.manifest,
            dpi=args.dpi,
            enable_ocr=not args.no_ocr,
        )
    except (RuntimeError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "source_pdf": manifest["source_pdf"],
                "total_pages": manifest["total_pages"],
                "total_slides": manifest["total_slides"],
                "total_figures": manifest["total_figures"],
                "manifest_path": str(
                    Path(args.manifest).resolve() if args.manifest else (Path(args.output_dir).resolve() / "asset_manifest.json")
                ),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
