#!/usr/bin/env python3
"""Isolated 5-stage new-user E2E audit and regression tests (fresh course, zero prior state)."""

from __future__ import annotations

import http.client
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import anki_sync  # noqa: E402
import claude_hooks  # noqa: E402
import compile_study_guide  # noqa: E402
import course_sync  # noqa: E402
import instructions_builder  # noqa: E402
import pdf_slide_indexer  # noqa: E402
import study_panel_mcp  # noqa: E402
import style_linter  # noqa: E402

VALID_EXT_ORIGIN = "chrome-extension://abcdefghijklmnopabcdefghijklmnop"


def _http_request(
    port: int,
    method: str,
    path: str,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 20.0,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        hdrs = dict(headers or {})
        if body is not None and "Content-Length" not in hdrs:
            hdrs["Content-Length"] = str(len(body))
        conn.request(method, path, body=body, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, data
    finally:
        conn.close()


class NewUserFreshCourseE2EAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.courses_root = self.tmp_path / "courses"
        self.downloads_dir = self.tmp_path / "downloads"
        self.token_path = self.tmp_path / "extension_token.json"
        self.profile_path = self.tmp_path / "profile.json"
        self.courses_root.mkdir(parents=True, exist_ok=True)
        self.downloads_dir.mkdir(parents=True, exist_ok=True)

        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "BRIGHTSPACE_COURSES_ROOT": str(self.courses_root),
                "BRIGHTSPACE_PROFILE_PATH": str(self.profile_path),
                "BSS_DOWNLOADS_DIR": str(self.downloads_dir),
                "BSS_EXTENSION_TOKEN_PATH": str(self.token_path),
            },
            clear=False,
        )
        self.env_patch.start()
        self.profile_patch = mock.patch.object(
            study_panel_mcp,
            "load_user_profile",
            return_value={
                "courses_root": str(self.courses_root),
                "downloads_dir": str(self.downloads_dir),
            },
        )
        self.save_profile_patch = mock.patch.object(
            study_panel_mcp,
            "save_user_profile",
            return_value=None,
        )
        self.persist_patch = mock.patch.object(
            study_panel_mcp,
            "_persist_last_course_dir",
            return_value=None,
        )
        self.profile_patch.start()
        self.save_profile_patch.start()
        self.persist_patch.start()

        self.ext_token = study_panel_mcp._load_or_create_extension_token()
        self.server = study_panel_mcp.serve_http(
            host="127.0.0.1",
            port=0,
            open_browser=False,
            courses_root=str(self.courses_root),
        )
        self.port = self.server.bound_port
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=5)
        self.persist_patch.stop()
        self.save_profile_patch.stop()
        self.profile_patch.stop()
        self.env_patch.stop()
        self.tmp.cleanup()

    def _auth_headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-BSS-Extension-Token": self.ext_token,
            "Origin": VALID_EXT_ORIGIN,
        }

    def _make_file(self, name: str, content: bytes) -> Path:
        path = self.downloads_dir / name
        path.write_bytes(content)
        return path

    def _make_toc_zip(self, name: str) -> Path:
        zip_path = self.downloads_dir / name
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("00 Course Info/Course_Syllabus.pdf", b"%PDF-1.4\n% PHYS2101 syllabus\n%%EOF\n")
            zf.writestr("Week 1 Lectures/Lecture_01_Electric_Fields.pdf", b"%PDF-1.4\n% Lecture 1\n%%EOF\n")
            zf.writestr("Labs/Lab_01_Oscilloscope_Guide.pdf", b"%PDF-1.4\n% Lab 1\n%%EOF\n")
            zf.writestr("Assignments/Assignment_01_Vectors.pdf", b"%PDF-1.4\n% Assignment 1\n%%EOF\n")
            zf.writestr("Exam Prep/Official_Formula_Sheet.pdf", b"%PDF-1.4\n% Formula sheet\n%%EOF\n")
        return zip_path

    def test_full_five_stage_fresh_course_audit(self) -> None:
        # ---- Stage 1: Fresh Download & Chrome Extension Pairing ----
        st_status, _, body_status = _http_request(
            self.port, "GET", "/api/extension/status", headers=self._auth_headers()
        )
        self.assertEqual(st_status, 200)
        status_json = json.loads(body_status.decode("utf-8"))
        self.assertTrue(status_json.get("ok"))
        self.assertTrue(status_json.get("paired"))

        # Reject Brightspace Home.htm HTML wrapper with HTTP 400
        home_html = self._make_file("Home.htm", b"<html><body>Brightspace Shell</body></html>")
        st_html, _, body_html = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(home_html),
                "source_url": "https://demo.brightspace.com/d2l/home/88421",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_html, 400, f"Expected 400 for Home.htm, got {st_html}: {body_html}")

        # Block excluded assessment/LTI URLs with HTTP 403
        quiz_pdf = self._make_file("Midterm_Quiz.pdf", b"%PDF-1.4\n% quiz\n%%EOF\n")
        st_quiz, _, _ = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(quiz_pdf),
                "source_url": "https://demo.brightspace.com/d2l/lms/quizzing/user/attempt/1",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_quiz, 403)

        # Import full TOC ZIP for a brand-new course (Blocker 2 regression check: persists org_unit_id)
        toc_zip = self._make_toc_zip("PHYS2101_TOC.zip")
        st_zip, _, body_zip = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(toc_zip),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/Home",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
                "course_title": "PHYS2101 Electricity and Magnetism",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_zip, 200, f"ZIP import failed: {body_zip}")
        zip_json = json.loads(body_zip.decode("utf-8"))
        self.assertEqual(zip_json.get("status"), "imported")
        course_dir = self.courses_root / "PHYS2101"
        self.assertTrue((course_dir / "course_config.json").is_file())
        self.assertTrue((course_dir / "manifest.json").is_file())

        cfg_after_zip, _ = course_sync.load_course_state(course_dir)
        self.assertEqual(cfg_after_zip.get("org_unit_id"), "88421")

        # Single-file PDF import (Blocker 1 regression check: primary + active_for_query set)
        lec_pdf = self._make_file("Lecture_03_Gauss_Law.pdf", b"%PDF-1.4\n% Gauss Law\n%%EOF\n")
        st_pdf, _, body_pdf = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(lec_pdf),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/download/3",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
                "module_title": "Week 2 Lectures",
                "topic_title": "Lecture 3 Gauss Law",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_pdf, 200, f"Single PDF import failed: {body_pdf}")
        pdf_json = json.loads(body_pdf.decode("utf-8"))
        self.assertEqual(pdf_json.get("status"), "imported")
        pdf_tid = pdf_json["topic_id"]

        # Duplicate SHA-256 single-file import skipped cleanly
        lec_pdf_dup = self._make_file("Lecture_03_Gauss_Law (1).pdf", lec_pdf.read_bytes())
        st_dup, _, body_dup = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(lec_pdf_dup),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/download/3",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_dup, 200)
        self.assertEqual(json.loads(body_dup.decode("utf-8")).get("status"), "duplicate_skipped")

        # Single-file unsupported extension (.xlsx) must be primary=True, active_for_query=False
        lab_xlsx = self._make_file("Lab_01_Measurements.xlsx", b"PK\x03\x04fake-xlsx-data")
        st_xlsx, _, body_xlsx = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(lab_xlsx),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/download/4",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
                "module_title": "Labs",
                "topic_title": "Lab 1 Measurements",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_xlsx, 200, f"XLSX import failed: {body_xlsx}")
        xlsx_tid = json.loads(body_xlsx.decode("utf-8"))["topic_id"]

        # ---- Stage 2: Automatic Course Initialization & Organization ----
        for folder in (
            "00-Course-Info",
            "01-Lectures",
            "02-Tutorials-Labs",
            "03-Assignments-Projects",
            "04-Readings-References",
            "05-Review",
        ):
            self.assertTrue((course_dir / "sources" / folder).is_dir(), f"Missing {folder}")

        cfg, manifest = course_sync.load_course_state(course_dir)
        self.assertEqual(cfg.get("strictness_level"), "level_1_open")
        self.assertEqual(cfg.get("source_lock_mode"), "local_only")
        self.assertTrue(manifest["items"][pdf_tid]["is_primary_source"])
        self.assertTrue(manifest["items"][pdf_tid]["active_for_query"])
        self.assertTrue(manifest["items"][xlsx_tid]["is_primary_source"])
        self.assertFalse(manifest["items"][xlsx_tid]["active_for_query"])

        state = study_panel_mcp.build_state(str(course_dir), str(self.courses_root))
        discovered_codes = [c["course_code"] for c in state["courses"]]
        self.assertIn("PHYS2101", discovered_codes)
        categories = {it.get("category") for it in state["manifest"]["items"].values()}
        self.assertIn("00-Course-Info", categories)
        self.assertIn("01-Lectures", categories)
        self.assertIn("02-Tutorials-Labs", categories)
        self.assertIn("03-Assignments-Projects", categories)

        # ---- Stage 3: Automated NotebookLM Setup ----
        bundle_before = instructions_builder.build_custom_instructions_bundle(course_dir)
        self.assertIn("## Block A:", bundle_before["instructions"])
        self.assertIn("## Block B:", bundle_before["instructions"])
        self.assertLessEqual(bundle_before["char_count"], 9500)
        self.assertEqual(len(bundle_before["hash"]), 64)
        self.assertTrue(bundle_before["drift_detected"])

        written = instructions_builder.write_custom_instructions_file(course_dir, mark_synced=True)
        self.assertTrue(Path(written["path"]).is_file())
        self.assertFalse(written["drift_detected"])
        bundle_after = instructions_builder.build_custom_instructions_bundle(course_dir)
        self.assertFalse(bundle_after["drift_detected"])

        status_proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "course_sync.py"), "status", "--course-dir", str(course_dir), "--json"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(status_proc.returncode, 0, status_proc.stderr)
        status_payload = json.loads(status_proc.stdout)
        self.assertEqual(len(status_payload["courses"]), 1)
        self.assertEqual(status_payload["courses"][0]["course_code"], "PHYS2101")
        self.assertGreater(status_payload["courses"][0]["active_count"], 0)
        self.assertEqual(status_payload["courses"][0]["notebook_url"], "")

        status_text_proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "course_sync.py"), "status", "--course-dir", str(course_dir)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(status_text_proc.returncode, 0, status_text_proc.stderr)
        self.assertIn("/setupfull course", status_text_proc.stdout)

        # ---- Stage 4: Source Locking Integrity (All 3 Levels) ----
        # Level 2 transition
        study_panel_mcp._tool_app_set_lock_mode({
            "course_dir": str(course_dir),
            "strictness_level": "level_2_research",
            "notebooklm_enabled": True,
            "notebook_url": "https://notebooklm.google.com/notebook/mock-123",
        })
        cfg_l2, _ = course_sync.load_course_state(course_dir)
        self.assertEqual(cfg_l2["strictness_level"], "level_2_research")

        # Level 3 transition
        study_panel_mcp._tool_app_set_lock_mode({
            "course_dir": str(course_dir),
            "strictness_level": "level_3_locked",
        })
        lock_l3 = course_sync.compute_lock_status(course_dir)
        self.assertEqual(lock_l3["strictness_level"], "level_3_locked")
        self.assertTrue(lock_l3["is_securely_locked"], f"Violations: {lock_l3['violations']}")
        self.assertGreater(lock_l3["pending_nlm_sync_count"], 0)

        # Toggle single-file extension-imported PDF inactive -> active sets dirty chat flag
        study_panel_mcp._tool_app_toggle_source({"course_dir": str(course_dir), "topic_id": pdf_tid, "active": False})
        study_panel_mcp._tool_app_toggle_source({"course_dir": str(course_dir), "topic_id": pdf_tid, "active": True})
        cfg_dirty, _ = course_sync.load_course_state(course_dir)
        self.assertTrue(cfg_dirty["sync"]["notebooklm"]["sources_dirty_chat_reset_needed"])

        self.assertTrue(claude_hooks._clear_chat_reset_if_dirty(course_dir))
        cfg_clean, _ = course_sync.load_course_state(course_dir)
        self.assertFalse(cfg_clean["sync"]["notebooklm"]["sources_dirty_chat_reset_needed"])

        # Anki Col 5 stripping under level_3_locked
        tsv = anki_sync.export_anki_tsv(
            [{"front": "Gauss Law", "back": "Flux = Q/eps0", "explanation": "Should be stripped", "source": "L3"}],
            deck="PHYS2101",
            strictness_level="level_3_locked",
        )
        ok_tsv, tsv_errs = anki_sync.lint_anki_tsv(tsv, strictness_level="level_3_locked")
        self.assertTrue(ok_tsv, f"TSV lint errors: {tsv_errs}")
        data_row = [ln for ln in tsv.splitlines() if ln and not ln.startswith("#")][0]
        self.assertEqual(data_row.split("\t")[4], "")

        # claude_hooks forbidden paths with Windows backslashes -> exit code 2
        for forbidden in (
            r"C:\Courses\PHYS2101\course_config.json",
            r"sources\03-Discovery-Reports\report.md",
        ):
            code, _ = claude_hooks.handle_pre_tool_use({
                "tool_name": "mcp__notebooklm__source_add",
                "tool_input": {"file_path": forbidden},
                "cwd": str(course_dir),
            })
            self.assertEqual(code, 2, f"Expected exit 2 for {forbidden}")

        # New extension imports (.pdf and .xlsx) must NEVER silently unlock a level_3_locked course
        new_pdf = self._make_file("Lecture_04_Potential.pdf", b"%PDF-1.4\n% Electric Potential\n%%EOF\n")
        st_new_pdf, _, _ = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(new_pdf),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/download/5",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
                "module_title": "Week 3 Lectures",
                "topic_title": "Lecture 4 Electric Potential",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_new_pdf, 200)
        new_xlsx = self._make_file("Lab_02_RawData.xlsx", b"PK\x03\x04fake-xlsx-2")
        st_new_xlsx, _, _ = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(new_xlsx),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/download/6",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
                "module_title": "Labs",
                "topic_title": "Lab 2 Raw Data",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_new_xlsx, 200)

        lock_after = course_sync.compute_lock_status(course_dir)
        self.assertEqual(lock_after["strictness_level"], "level_3_locked")
        self.assertEqual(lock_after["lock_mode"], "strict_notebooklm")
        self.assertTrue(lock_after["is_securely_locked"], f"Unlocked after import: {lock_after['violations']}")
        self.assertTrue(lock_after["sources_dirty_chat_reset_needed"])

        # ---- Stage 5: Study Guide, Grounding Check & Cheat Sheet Creation ----
        dep_status = pdf_slide_indexer.check_dependencies()
        self.assertIsInstance(dep_status.pymupdf_available, bool)
        if dep_status.pymupdf_available:
            import pymupdf  # type: ignore[import-not-found]

            synth_pdf = self.tmp_path / "synth_slides.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=720, height=405)
            page.insert_text((72, 72), "Gauss Law Slide 1")
            doc.save(str(synth_pdf))
            doc.close()
            idx_out = pdf_slide_indexer.index_pdf_slides(
                synth_pdf, self.tmp_path / "slide_assets", enable_ocr=False
            )
            self.assertEqual(idx_out["total_slides"], 1)

        # Smart DOCX naming from Markdown heading
        notes_md = self.tmp_path / "notes.md"
        notes_md.write_text("# Electrostatics Review Guide\n\nGauss law relates flux to enclosed charge.\n", encoding="utf-8")
        self.assertEqual(study_panel_mcp._smart_compile_stem(notes_md), "Electrostatics_Review_Guide")

        # Blocker 3 regression check: missing python-docx returns exit 1 and concise ERROR line (no traceback)
        err_buf = io.StringIO()
        with mock.patch.dict(sys.modules, {"docx": None}):
            with redirect_stderr(err_buf):
                rc = compile_study_guide.main([
                    "compile",
                    "--input",
                    str(notes_md),
                    "--docx",
                    str(self.tmp_path / "out.docx"),
                ])
        err_text = err_buf.getvalue()
        self.assertEqual(rc, 1)
        self.assertIn("ERROR: python-docx is required", err_text)
        self.assertNotIn("Traceback", err_text)

        # Style linter catches em-dash and banned phrase; clean text scores 100
        bad_style = style_linter.lint_style("Let us delve into this topic \u2014 it is pivotal.")
        self.assertLess(bad_style["style_score"], 100)
        self.assertGreaterEqual(bad_style["findings_count"], 2)
        good_style = style_linter.lint_style("Electric flux equals enclosed charge divided by vacuum permittivity.")
        self.assertEqual(good_style["style_score"], 100)

        # Cheat sheet generation with (FS Pg. X) and [MEM], rejecting worked examples & past exam tags
        cs_res = compile_study_guide.generate_cheat_sheet(
            course_code="PHYS2101",
            sections=[{
                "title": "Electrostatics",
                "items": [
                    "[MEM] Choose Gaussian surface matching symmetry before integrating.",
                    "Reference Coulomb law on official formula sheet (FS Pg. 1).",
                ],
                "note": "Check units before final substitution.",
            }],
            mode="print_default",
            output_dir=self.tmp_path / "cheatsheet",
            compile_pdf=False,
        )
        self.assertTrue(cs_res["lint"]["compliant"])
        self.assertTrue(Path(cs_res["tex_path"]).is_file())

        bad_lint = compile_study_guide.lint_exam_compliance("Worked example: E = 5 * 2 = 10 N/C (MT1 Q3)")
        self.assertFalse(bad_lint["compliant"])
        self.assertGreaterEqual(bad_lint["violation_count"], 2)

    def test_regression_course_code_sanitization_and_html_wrapper_regex(self) -> None:
        # #4: spaces, underscores, and Windows reserved names stay identical to cmd_init
        self.assertEqual(
            study_panel_mcp._derive_course_code_from_zip(Path("CS_101 Table of Contents.zip")),
            course_sync.sanitize_windows_segment("CS_101", fallback="COURSE"),
        )
        self.assertEqual(
            study_panel_mcp._derive_course_code_from_zip(Path("CON.zip")),
            "CON_file",
        )
        self.assertEqual(
            course_sync.sanitize_windows_segment("CON_file", fallback="COURSE"),
            "CON_file",
        )

        # Space/underscore ZIP import via HTTP resolves cleanly
        spaced_zip = self._make_toc_zip("CS_101 Table of Contents.zip")
        st_spaced, _, body_spaced = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(spaced_zip),
                "course_code": "CS_101",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_spaced, 200, f"Spaced/underscore ZIP failed: {body_spaced}")
        spaced_json = json.loads(body_spaced.decode("utf-8"))
        self.assertEqual(spaced_json["course_code"], "CS-101")
        self.assertTrue((self.courses_root / "CS-101" / "course_config.json").is_file())

        # #5: legitimate viewContent HTML is allowed; /Home/ wrapper is rejected (HTTP 400)
        legit_html = self._make_file("Week1_Notes.html", b"<html><body><h1>Week 1 Notes</h1></body></html>")
        st_legit, _, body_legit = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(legit_html),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/viewContent/99123/View",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_legit, 200, f"Expected 200 for viewContent HTML, got {st_legit}: {body_legit}")

        wrap_html = self._make_file("Course_Home.html", b"<html><body>Home</body></html>")
        st_wrap, _, _ = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(wrap_html),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/Home/",
                "org_unit_id": "88421",
                "course_code": "PHYS2101",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_wrap, 400)

    def test_regression_screen2_single_file_and_dirty_extract_isolation(self) -> None:
        # #7: 0-byte and SSO login HTML disguised as .pdf rejected with HTTP 400
        empty_pdf = self._make_file("Empty_Lecture.pdf", b"")
        st_empty, _, _ = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(empty_pdf),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/download/10",
                "course_code": "PHYS2101",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_empty, 400)

        sso_pdf = self._make_file("SSO_Redirect.pdf", b"<!DOCTYPE html><html><title>Sign in</title></html>")
        st_sso, _, _ = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            body=json.dumps({
                "file_path": str(sso_pdf),
                "source_url": "https://demo.brightspace.com/d2l/le/content/88421/download/11",
                "course_code": "PHYS2101",
            }).encode("utf-8"),
            headers=self._auth_headers(),
        )
        self.assertEqual(st_sso, 400)

        # #6: dirty .sync_staging/toc_unzipped does not leak into a second module ZIP without toc.json
        course_dir = self.courses_root / "MODTEST"
        course_sync.main(["init", "--course", "MODTEST", "--root", str(self.courses_root)])
        dirty_dir = course_dir / ".sync_staging" / "toc_unzipped"
        dirty_dir.mkdir(parents=True, exist_ok=True)
        (dirty_dir / "Stale_Old_File.pdf").write_bytes(b"%PDF-1.4\n% stale\n%%EOF\n")
        (dirty_dir / "toc.json").write_text(
            json.dumps({
                "Modules": [{
                    "Title": "Old Module",
                    "Topics": [{
                        "TopicId": "stale-1",
                        "Title": "Stale Old File",
                        "TypeIdentifier": "File",
                        "filename": "Stale_Old_File.pdf",
                    }],
                }]
            }),
            encoding="utf-8",
        )

        mod2_zip = self.downloads_dir / "MODTEST_Module2.zip"
        with zipfile.ZipFile(mod2_zip, "w") as zf:
            zf.writestr("Module 2/Lecture_02_Clean.pdf", b"%PDF-1.4\n% clean module 2\n%%EOF\n")

        study_panel_mcp._tool_app_import_brightspace_zip({
            "zip_path": str(mod2_zip),
            "courses_root": str(self.courses_root),
            "course_code": "MODTEST",
        })
        _, man = course_sync.load_course_state(course_dir)
        titles = {str(it.get("title") or "") for it in man.get("items", {}).values()}
        self.assertNotIn("Stale Old File", titles)
        self.assertTrue(any("Lecture 02 Clean" in t for t in titles))

    def test_regression_2level_status_lock_migration_and_drive_guards(self) -> None:
        # #11: 2-level semester discovery via status --courses-root
        fall_root = self.courses_root / "Fall 2026"
        fall_root.mkdir(parents=True, exist_ok=True)
        course_sync.main(["init", "--course", "PHYS2101", "--root", str(fall_root)])
        cdir = fall_root / "PHYS2101"

        status_proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "course_sync.py"), "status", "--courses-root", str(self.courses_root), "--json"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(status_proc.returncode, 0, status_proc.stderr)
        codes = [row["course_code"] for row in json.loads(status_proc.stdout)["courses"]]
        self.assertIn("PHYS2101", codes)

        # #12: .jpeg allowed, Drive-only forbidden/quarantine blocked, legacy lock migration
        self.assertIn(".jpeg", course_sync.NOTEBOOKLM_ALLOWED_EXTENSIONS)
        ok_jpeg, _ = course_sync.is_item_nlm_supported({
            "topic_id": "img-1",
            "status": "downloaded",
            "is_primary_source": True,
            "local_path": "sources/01-Lectures/diagram.jpeg",
        })
        self.assertTrue(ok_jpeg)

        ok_drive_forb, _ = course_sync.is_item_nlm_supported({
            "topic_id": "drv-forb",
            "status": "drive_indexed",
            "is_primary_source": True,
            "local_path": None,
            "drive_file_id": "fid_forb",
            "original_filename": "MANIFEST.JSON",
        })
        self.assertFalse(ok_drive_forb)

        ok_drive_quar, _ = course_sync.is_item_nlm_supported({
            "topic_id": "drv-quar",
            "status": "drive_indexed",
            "is_primary_source": True,
            "local_path": None,
            "drive_file_id": "fid_quar",
            "category": "03-Discovery-Reports",
            "is_discovery_quarantined": True,
        })
        self.assertFalse(ok_drive_quar)

        # Legacy strict_notebooklm without notebook_url migrates to level_2_research / local_and_notebooklm
        cfg, man = course_sync.load_course_state(cdir)
        cfg.pop("strictness_level", None)
        cfg["source_lock_mode"] = "strict_notebooklm"
        cfg["sync"]["notebooklm"]["enabled"] = True
        cfg["sync"]["notebooklm"]["notebook_url"] = ""
        course_sync.save_json_atomic(cdir / "course_config.json", cfg)
        lock_migrated = course_sync.compute_lock_status(cdir)
        self.assertEqual(lock_migrated["strictness_level"], "level_2_research")
        self.assertEqual(lock_migrated["lock_mode"], "local_and_notebooklm")
        self.assertFalse(lock_migrated["is_securely_locked"])

    def test_regression_compiler_csv_bullets_anki_paper_and_upload_temp_paths(self) -> None:
        # #10: Markdown bullets/images/math containing commas are NOT parsed as CSV tables
        self.assertFalse(compile_study_guide._looks_like_csv_block(["- alpha, beta", "- gamma, delta"]))
        self.assertFalse(compile_study_guide._looks_like_csv_block(["* one, two", "* three, four"]))
        self.assertFalse(compile_study_guide._looks_like_csv_block(["1. first, second", "2. third, fourth"]))
        self.assertFalse(compile_study_guide._looks_like_csv_block(["![a, b](x.png)", "![c, d](y.png)"]))
        self.assertFalse(compile_study_guide._looks_like_csv_block(["$$a, b$$", "$$c, d$$"]))

        md_bullets = "# Comma Test\n\n- Force, mass, acceleration\n- Work, energy, power\n"
        parsed = compile_study_guide.compile_study_guide(md_bullets, layout_mode="anki_paper")
        self.assertEqual(len(parsed["tables"]), 0)

        # generate_cheat_sheet validates sections list and dict entries
        with self.assertRaises(ValueError):
            compile_study_guide.generate_cheat_sheet("PHYS2101", {"bad": "shape"})  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            compile_study_guide.generate_cheat_sheet("PHYS2101", ["not-a-dict"])  # type: ignore[list-item]

        # anki_paper DOCX renders real block text instead of literal "{N} study block(s)"
        try:
            import docx  # type: ignore[import-not-found]
        except ImportError:
            docx = None
        if docx is not None:
            anki_doc = self.tmp_path / "anki_cards.docx"
            compile_study_guide.compile_study_guide(
                "# Topic\n\nEffective stress controls shear strength.\n",
                layout_mode="anki_paper",
                output_docx=anki_doc,
            )
            loaded = docx.Document(str(anki_doc))
            cell_texts = [row.cells[1].text for row in loaded.tables[0].rows[1:]]
            self.assertTrue(any("Effective stress controls shear strength." in t for t in cell_texts))
            self.assertFalse(any("study block(s)" in t for t in cell_texts))

        # #13: /api/upload compile_verify does not return about-to-be-deleted tmp_path
        tex_bytes = b"\\documentclass{article}\\begin{document}Clean formula $E = mc^2$.\\end{document}\n"
        st_tex, _, body_tex = _http_request(
            self.port,
            "POST",
            "/api/upload",
            body=tex_bytes,
            headers={
                "X-BSS-Token": self.server.session_token,
                "X-BSS-Action": "compile_verify",
                "X-BSS-Filename": "sheet.tex",
            },
        )
        self.assertEqual(st_tex, 200, body_tex)
        tex_sc = json.loads(body_tex.decode("utf-8"))["structuredContent"]
        self.assertIsNone(tex_sc["output_path"])


if __name__ == "__main__":
    unittest.main()
