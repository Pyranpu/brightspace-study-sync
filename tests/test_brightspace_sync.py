"""Comprehensive stdlib unittest suite for course_sync.py and diff_docx.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import course_sync  # noqa: E402
import diff_docx  # noqa: E402
import gemini_refine  # noqa: E402


def make_minimal_docx(path: Path, paragraphs: list[str], core_title: str = "") -> None:
    """Create a valid minimal .docx archive programmatically."""
    p_xml = "".join(
        f"<w:p><w:r><w:t>{_xml_escape(text)}</w:t></w:r></w:p>" for text in paragraphs
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{p_xml}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
        if core_title:
            core_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                f"<dc:title>{_xml_escape(core_title)}</dc:title></cp:coreProperties>"
            )
            zf.writestr("docProps/core.xml", core_xml)


def make_minimal_pptx(path: Path, slide_texts: list[str], core_title: str = "") -> None:
    """Create a valid minimal .pptx archive programmatically."""
    t_xml = "".join(
        f"<a:p><a:r><a:t>{_xml_escape(text)}</a:t></a:r></a:p>" for text in slide_texts
    )
    slide_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f"<p:cSld><p:spTree><p:sp><p:txBody>{t_xml}</p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("ppt/slides/slide1.xml", slide_xml)
        if core_title:
            core_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                f"<dc:title>{_xml_escape(core_title)}</dc:title></cp:coreProperties>"
            )
            zf.writestr("docProps/core.xml", core_xml)


def make_minimal_pdf(path: Path, title: str = "") -> None:
    """Create a minimal PDF byte stream with optional /Title metadata."""
    meta = f"<< /Title ({title}) >>" if title else "<< /Producer (Test) >>"
    content = (
        b"%PDF-1.4\n"
        b"1 0 obj\n" + meta.encode("latin-1") + b"\nendobj\n"
        b"%%EOF\n"
    )
    path.write_bytes(content)


def _xml_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


class CourseSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="bss_test_"))
        self.root = self.tmp / "Brightspace-Courses"
        self.fixture_toc = REPO_ROOT / "tests" / "fixtures" / "sample_toc.json"
        self._profile_patch = mock.patch.dict(
            os.environ,
            {"BRIGHTSPACE_PROFILE_PATH": str(self.tmp / "default_profile.json")},
        )
        self._profile_patch.start()

    def tearDown(self) -> None:
        self._profile_patch.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run_cli(self, argv: list[str]) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = course_sync.main(argv)
        return code, buf.getvalue()

    def _init_course(self, code_name: str = "ENG201") -> Path:
        rc, _ = self._run_cli(
            [
                "init",
                "--course",
                code_name,
                "--title",
                "Engineering Mechanics",
                "--url",
                "https://lms.example.edu/d2l/home/12345",
                "--org-unit-id",
                "12345",
                "--root",
                str(self.root),
            ]
        )
        self.assertEqual(rc, 0)
        return self.root / code_name

    def _prepare_sample_downloads_and_html(self) -> tuple[Path, Path]:
        dl_dir = self.tmp / "downloads"
        html_dir = self.tmp / "html"
        dl_dir.mkdir(parents=True, exist_ok=True)
        html_dir.mkdir(parents=True, exist_ok=True)

        make_minimal_pdf(dl_dir / "syllabus_2026_final.pdf", title="Course Syllabus 2026")
        make_minimal_pdf(dl_dir / "FINAL_v2_export.pdf", title="Lecture 3 Statics")
        make_minimal_pptx(
            dl_dir / "export_deck_04.pptx",
            ["Lecture 4 Equilibrium", "Force balance"],
            core_title="Lecture 4 Slides",
        )
        make_minimal_pdf(dl_dir / "tut_05_raw.pdf", title="Tutorial 5 Research Skills")
        make_minimal_docx(
            dl_dir / "blob_99182.docx",
            ["Assignment 1 Design Report", "Body paragraph"],
            core_title="Assignment 1 Deliverable",
        )
        make_minimal_pdf(dl_dir / "prep_sheet.pdf", title="Midterm Review")
        # Even if a quiz file happens to be in downloads, it must never be ingested
        make_minimal_pdf(dl_dir / "4003_quiz.pdf", title="Quiz 1")

        (html_dir / "welcome_overview.html").write_text(
            "<html><head><style>body{color:red}</style><script>alert(1)</script></head>"
            "<body><h1>Welcome</h1><p>Read the <strong>syllabus</strong> and "
            "<a href='https://example.org/guide'>course guide</a>.</p>"
            "<ul><li>Step one</li><li>Step two</li></ul>"
            "<table><tr><th>Week</th><th>Topic</th></tr><tr><td>1</td><td>Intro</td></tr></table>"
            "</body></html>",
            encoding="utf-8",
        )
        return dl_dir, html_dir

    def test_init_scaffolds_workspace(self) -> None:
        course_dir = self._init_course("ENG201")
        expected_dirs = [
            "sources/00-Course-Info",
            "sources/01-Lectures",
            "sources/02-Tutorials-Labs",
            "sources/03-Assignments-Projects",
            "sources/04-Readings-References",
            "sources/05-Review",
            "sources/99-Unsorted",
            "pages",
            "pages/links",
            "notes",
            "style-guides",
        ]
        for rel in expected_dirs:
            self.assertTrue((course_dir / rel).is_dir(), f"Missing {rel}")

        for fname in ("course_config.json", "manifest.json", "AGENTS.md", "CLAUDE.md", ".gitignore"):
            self.assertTrue((course_dir / fname).is_file(), f"Missing {fname}")

        gitignore = (course_dir / ".gitignore").read_text(encoding="utf-8")
        for blocked in ("sources/", "pages/", "*.pdf", "*.pptx", "*.docx", "*.zip", ".env"):
            self.assertIn(blocked, gitignore)

        config, manifest = course_sync.load_course_state(course_dir)
        self.assertEqual(config["course_code"], "ENG201")
        self.assertEqual(config["source_lock_mode"], "local_only")
        self.assertFalse(config["sync"]["google_drive"]["enabled"])
        self.assertFalse(config["sync"]["notebooklm"]["enabled"])
        self.assertEqual(manifest["items"], {})

    def test_ingest_dry_run_and_full_ingest(self) -> None:
        course_dir = self._init_course("ENG201")
        dl_dir, html_dir = self._prepare_sample_downloads_and_html()

        rc, dry_out = self._run_cli(
            [
                "ingest",
                "--course-dir",
                str(course_dir),
                "--toc",
                str(self.fixture_toc),
                "--downloads-dir",
                str(dl_dir),
                "--html-dir",
                str(html_dir),
                "--dry-run",
            ]
        )
        self.assertEqual(rc, 0)
        self.assertIn("DRY RUN", dry_out)
        self.assertFalse((course_dir / "sync_report.md").exists())
        _, manifest_before = course_sync.load_course_state(course_dir)
        self.assertEqual(manifest_before["items"], {})

        rc, _ = self._run_cli(
            [
                "ingest",
                "--course-dir",
                str(course_dir),
                "--toc",
                str(self.fixture_toc),
                "--downloads-dir",
                str(dl_dir),
                "--html-dir",
                str(html_dir),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue((course_dir / "sync_report.md").is_file())

        _, manifest = course_sync.load_course_state(course_dir)
        items = manifest["items"]

        self.assertEqual(items["1001"]["category"], "00-Course-Info")
        self.assertTrue(items["1001"]["local_path"].startswith("sources/00-Course-Info/INFO"))
        self.assertEqual(items["2001"]["local_path"], "sources/01-Lectures/L03_Topic-Name.pdf")
        self.assertEqual(items["2002"]["local_path"], "sources/01-Lectures/L04_Deck.pptx")
        self.assertEqual(items["3001"]["local_path"], "sources/02-Tutorials-Labs/T05_Research-Skills.pdf")
        self.assertEqual(items["4001"]["category"], "03-Assignments-Projects")
        self.assertEqual(items["4002"]["category"], "05-Review")

        # HTML conversion check
        html_item = items["1002"]
        self.assertEqual(html_item["status"], "extracted_html")
        self.assertTrue(html_item["is_primary_source"])
        md_text = (course_dir / html_item["local_path"]).read_text(encoding="utf-8")
        self.assertIn("title: \"Welcome Overview\"", md_text)
        self.assertIn("# Welcome", md_text)
        self.assertIn("**syllabus**", md_text)
        self.assertIn("[course guide](https://example.org/guide)", md_text)
        self.assertNotIn("alert(1)", md_text)
        self.assertNotIn("color:red", md_text)

        # Hard assessment exclusion check
        for q_id in ("4003", "4004", "4005", "4006"):
            self.assertEqual(items[q_id]["status"], "excluded_assessment")
            self.assertFalse(items[q_id]["active_for_query"])
            self.assertFalse(items[q_id]["is_primary_source"])
            self.assertEqual(items[q_id]["local_path"], "")

        # External link and manual action
        self.assertEqual(items["4007"]["status"], "external_link_logged")
        self.assertFalse(items["4007"]["is_primary_source"])
        self.assertTrue((course_dir / items["4007"]["local_path"]).is_file())
        self.assertEqual(items["4008"]["status"], "needs_manual_action")
        self.assertFalse(items["4008"]["active_for_query"])

    def test_dom_fallback_toc_and_collisions_and_windows_reserved(self) -> None:
        course_dir = self._init_course("CS101")
        dl_dir = self.tmp / "dom_dl"
        dl_dir.mkdir(parents=True, exist_ok=True)
        make_minimal_pdf(dl_dir / "CON.pdf", title="CON")
        make_minimal_pdf(dl_dir / "a.pdf", title="Lecture 1")
        make_minimal_pdf(dl_dir / "b.pdf", title="Lecture 1")

        dom_toc = {
            "modules": [
                {
                    "title": "Misc",
                    "topics": [
                        {
                            "id": "t1",
                            "title": "CON",
                            "type": "file",
                            "filename": "CON.pdf",
                        },
                        {
                            "id": "t2",
                            "title": "Lecture 1: Basics",
                            "type": "file",
                            "filename": "a.pdf",
                        },
                        {
                            "id": "t3",
                            "title": "Lecture 1: Basics",
                            "type": "file",
                            "filename": "b.pdf",
                        },
                    ],
                }
            ]
        }
        toc_path = self.tmp / "dom_toc.json"
        toc_path.write_text(json.dumps(dom_toc), encoding="utf-8")

        self.assertEqual(course_sync.sanitize_windows_filename("CON.pdf"), "CON_file.pdf")
        self.assertEqual(course_sync.sanitize_windows_filename("a<b>c:d?.pdf"), "a-b-c-d.pdf")

        rc, _ = self._run_cli(
            [
                "ingest",
                "--course-dir",
                str(course_dir),
                "--toc",
                str(toc_path),
                "--downloads-dir",
                str(dl_dir),
            ]
        )
        self.assertEqual(rc, 0)
        _, manifest = course_sync.load_course_state(course_dir)
        items = manifest["items"]
        self.assertEqual(items["t1"]["local_path"], "sources/99-Unsorted/U_CON_file.pdf")
        self.assertEqual(items["t2"]["local_path"], "sources/01-Lectures/L01_Basics.pdf")
        self.assertEqual(items["t3"]["local_path"], "sources/01-Lectures/L01_Basics-2.pdf")

    def test_idempotency_and_locked_preservation(self) -> None:
        course_dir = self._init_course("ENG201")
        dl_dir, html_dir = self._prepare_sample_downloads_and_html()
        args = [
            "ingest",
            "--course-dir",
            str(course_dir),
            "--toc",
            str(self.fixture_toc),
            "--downloads-dir",
            str(dl_dir),
            "--html-dir",
            str(html_dir),
        ]
        self.assertEqual(self._run_cli(args)[0], 0)
        _, m1 = course_sync.load_course_state(course_dir)
        orig_path = m1["items"]["2001"]["local_path"]

        # Re-ingest unchanged: path must remain identical (no -2 duplicate)
        self.assertEqual(self._run_cli(args)[0], 0)
        _, m2 = course_sync.load_course_state(course_dir)
        self.assertEqual(m2["items"]["2001"]["local_path"], orig_path)
        self.assertFalse((course_dir / "sources/01-Lectures/L03_Topic-Name-2.pdf").exists())

        # Lock item with custom path and category, update file bytes, re-ingest
        custom_rel = "sources/04-Readings-References/Custom-Pinned.pdf"
        custom_abs = course_dir / custom_rel
        shutil.move(course_dir / orig_path, custom_abs)
        m2["items"]["2001"]["locked"] = True
        m2["items"]["2001"]["local_path"] = custom_rel
        m2["items"]["2001"]["category"] = "04-Readings-References"
        course_sync.save_json_atomic(course_dir / "manifest.json", m2)

        make_minimal_pdf(dl_dir / "FINAL_v2_export.pdf", title="Lecture 3 Statics Revised")
        self.assertEqual(self._run_cli(args)[0], 0)
        _, m3 = course_sync.load_course_state(course_dir)
        self.assertEqual(m3["items"]["2001"]["local_path"], custom_rel)
        self.assertEqual(m3["items"]["2001"]["category"], "04-Readings-References")
        self.assertIn(b"Revised", custom_abs.read_bytes())

    def test_sync_plan_isolation_custom_instructions_lock_and_mark_synced(self) -> None:
        course_dir = self._init_course("ENG201")
        dl_dir, html_dir = self._prepare_sample_downloads_and_html()
        self._run_cli(
            [
                "ingest",
                "--course-dir",
                str(course_dir),
                "--toc",
                str(self.fixture_toc),
                "--downloads-dir",
                str(dl_dir),
                "--html-dir",
                str(html_dir),
            ]
        )

        # Disabled by default -> exit code 2
        rc_disabled, _ = self._run_cli(
            ["sync-plan", "--course-dir", str(course_dir), "--target", "notebooklm"]
        )
        self.assertEqual(rc_disabled, 2)

        # Initial lock status is unlocked
        lock_init = course_sync.compute_lock_status(course_dir)
        self.assertFalse(lock_init["is_securely_locked"])
        self.assertEqual(lock_init["quota_pool_label"], "Antigravity Local")

        # Enable both targets + strict_notebooklm
        config, manifest = course_sync.load_course_state(course_dir)
        config["source_lock_mode"] = "strict_notebooklm"
        config["strictness_level"] = "level_3_locked"
        config["sync"]["google_drive"]["enabled"] = True
        config["sync"]["notebooklm"]["enabled"] = True
        config["sync"]["notebooklm"]["notebook_url"] = "https://notebooklm.google.com/notebook/abc"
        course_sync.save_json_atomic(course_dir / "course_config.json", config)

        # Put > 12000 chars of style guide to verify strict 10k cap
        (course_dir / "style-guides" / "report-style.md").write_text(
            "STYLE RULE\n" + ("X" * 12000), encoding="utf-8"
        )

        lock_ok = course_sync.compute_lock_status(course_dir)
        self.assertTrue(lock_ok["is_securely_locked"])
        self.assertEqual(lock_ok["quota_pool_label"], "NotebookLM API Pool")
        self.assertIn("LOCKED", lock_ok["status_label"])

        # Add a non-primary active violation and confirm compute_lock_status catches it
        manifest["items"]["bad_item"] = {
            "topic_id": "bad_item",
            "status": "external_link_logged",
            "local_path": "style-guides/report-style.md",
            "active_for_query": True,
            "is_primary_source": False,
        }
        course_sync.save_json_atomic(course_dir / "manifest.json", manifest)
        lock_bad = course_sync.compute_lock_status(course_dir)
        self.assertFalse(lock_bad["is_securely_locked"])
        self.assertTrue(any("bad_item" in v for v in lock_bad["violations"]))

        del manifest["items"]["bad_item"]
        course_sync.save_json_atomic(course_dir / "manifest.json", manifest)

        # NotebookLM sync-plan checks
        rc_nlm, nlm_out = self._run_cli(
            ["sync-plan", "--course-dir", str(course_dir), "--target", "notebooklm"]
        )
        self.assertEqual(rc_nlm, 0)
        nlm_plan = json.loads(nlm_out)
        nlm_paths = [i["local_path"] for i in nlm_plan["items"]]
        self.assertTrue(len(nlm_paths) >= 6)
        for p in nlm_paths:
            self.assertTrue(p.startswith(("sources/", "pages/")))
            self.assertNotIn("pages/links/", p)
            self.assertNotIn("style-guides/", p)

        custom_inst_path = course_dir / "notebooklm_custom_instructions.txt"
        self.assertTrue(custom_inst_path.is_file())
        self.assertLessEqual(len(custom_inst_path.read_text(encoding="utf-8")), 10000)

        # Mark synced for notebooklm and google_drive
        first_tid = nlm_plan["items"][0]["topic_id"]
        rc_ms, _ = self._run_cli(
            [
                "mark-synced",
                "--course-dir",
                str(course_dir),
                "--target",
                "notebooklm",
                "--topic-id",
                first_tid,
            ]
        )
        self.assertEqual(rc_ms, 0)
        _, nlm_out2 = self._run_cli(
            ["sync-plan", "--course-dir", str(course_dir), "--target", "notebooklm"]
        )
        nlm_plan2 = json.loads(nlm_out2)
        self.assertEqual(nlm_plan2["count"], nlm_plan["count"] - 1)

        rc_drv, drv_out = self._run_cli(
            ["sync-plan", "--course-dir", str(course_dir), "--target", "google_drive"]
        )
        self.assertEqual(rc_drv, 0)
        drv_plan = json.loads(drv_out)
        self.assertGreater(drv_plan["count"], 0)
        self._run_cli(
            [
                "mark-synced",
                "--course-dir",
                str(course_dir),
                "--target",
                "google_drive",
                "--topic-id",
                first_tid,
                "--remote-id",
                "gdrive_123",
            ]
        )
        _, drv_out2 = self._run_cli(
            ["sync-plan", "--course-dir", str(course_dir), "--target", "google_drive"]
        )
        self.assertEqual(json.loads(drv_out2)["count"], drv_plan["count"] - 1)

        rc_rep, rep_out = self._run_cli(["report", "--course-dir", str(course_dir)])
        self.assertEqual(rc_rep, 0)
        self.assertIn("Status Counts", rep_out)

    def test_diff_docx_exact_and_changes(self) -> None:
        orig = self.tmp / "orig.docx"
        same = self.tmp / "same.docx"
        rev = self.tmp / "rev.docx"
        html_out = self.tmp / "diff.html"

        make_minimal_docx(orig, ["Intro paragraph", "Method paragraph", "Conclusion"])
        make_minimal_docx(same, ["Intro paragraph", "Method paragraph", "Conclusion"])
        make_minimal_docx(rev, ["Intro paragraph", "Method paragraph edited", "New line", "Conclusion"])

        buf_same = io.StringIO()
        with contextlib.redirect_stdout(buf_same):
            rc_same = diff_docx.main([str(orig), str(same), "--fail-on-diff"])
        self.assertEqual(rc_same, 0)
        self.assertIn("EXACT TEXT MATCH", buf_same.getvalue())

        buf_diff = io.StringIO()
        with contextlib.redirect_stdout(buf_diff):
            rc_diff = diff_docx.main(
                [str(orig), str(rev), "--html-out", str(html_out), "--fail-on-diff"]
            )
        self.assertEqual(rc_diff, 1)
        out_txt = buf_diff.getvalue()
        self.assertIn("Unchanged: 2", out_txt)
        self.assertIn("Modified : 1", out_txt)
        self.assertIn("Added    : 1", out_txt)
        self.assertIn("Removed  : 0", out_txt)
        self.assertTrue(html_out.is_file())
        self.assertIn("Method paragraph edited", html_out.read_text(encoding="utf-8"))

    def test_no_em_dashes_in_core_scripts(self) -> None:
        for script_name in ("course_sync.py", "diff_docx.py", "gemini_refine.py", "study_panel_mcp.py"):
            txt = (SCRIPTS_DIR / script_name).read_text(encoding="utf-8")
            self.assertNotIn("\u2014", txt, f"Found em dash in {script_name}")
        for skill_rel in ("skills/gemini-refine/SKILL.md", "skills/setup/SKILL.md"):
            txt = (REPO_ROOT / skill_rel).read_text(encoding="utf-8")
            self.assertNotIn("\u2014", txt, f"Found em dash in {skill_rel}")

    def test_lessons_description_quicklink_quiz_and_zip_download_matching(self) -> None:
        course_dir = self._init_course("RES100")
        dl_dir = self.tmp / "res_dl"
        dl_dir.mkdir(parents=True, exist_ok=True)
        make_minimal_pdf(
            dl_dir / "Section_5_-_Sections_of_a_journal_article_graphic_-_text_version_.pdf",
            title="Sections of a Journal Article",
        )
        (dl_dir / "Course_intro_video_2022.mp4.zip").write_bytes(b"PK\x05\x06" + b"\x00" * 18)

        toc = {
            "Modules": [
                {
                    "ModuleId": 6619446,
                    "Title": "4.3.1 Sections of a Journal Article",
                    "Description": {
                        "Html": "<p>Read the <a href=\"/content/enforced/214833-cc000902/Section%205%20-%20Sections%20of%20a%20journal%20article%20graphic%20-%20text%20version%20.pdf\">text version</a>.</p>"
                    },
                    "Modules": [],
                    "Topics": [
                        {
                            "TopicId": 6619423,
                            "Title": "Source Type Quiz",
                            "TypeIdentifier": "Link",
                            "ActivityType": 4,
                            "Url": "/d2l/common/dialogs/quickLink/quickLink.d2l?ou=214833&type=quiz&rcode=123",
                        },
                        {
                            "TopicId": 6619424,
                            "Title": "Introductory Video",
                            "TypeIdentifier": "File",
                            "ActivityType": 1,
                            "Url": "/content/enforced/214833-cc000902/Course intro video 2022.mp4",
                        },
                    ],
                }
            ]
        }
        toc_path = self.tmp / "lessons_toc.json"
        toc_path.write_text(json.dumps(toc), encoding="utf-8")

        rc, _ = self._run_cli(
            [
                "ingest",
                "--course-dir",
                str(course_dir),
                "--toc",
                str(toc_path),
                "--downloads-dir",
                str(dl_dir),
            ]
        )
        self.assertEqual(rc, 0)
        _, manifest = course_sync.load_course_state(course_dir)
        items = manifest["items"]
        self.assertEqual(items["mod-6619446"]["status"], "extracted_html")
        self.assertTrue((course_dir / items["mod-6619446"]["local_path"]).is_file())
        self.assertEqual(items["emb-6619446-1"]["status"], "downloaded")
        self.assertEqual(items["6619423"]["status"], "excluded_assessment")
        self.assertEqual(items["6619424"]["status"], "downloaded")
        self.assertFalse(items["6619424"]["active_for_query"])

    def test_v020_three_gate_screening_incremental_preserve_summaries_deadlines_and_bundler(self) -> None:
        course_dir = self._init_course("CIV301")
        dl_dir = self.tmp / "v020_dl"
        dl_dir.mkdir(parents=True, exist_ok=True)
        make_minimal_pdf(dl_dir / "lec1.pdf", title="Lecture 1")
        # Bad SSO HTML masquerading as PDF + empty 0-byte file
        (dl_dir / "sso_broken.pdf").write_text("<!DOCTYPE html><html><title>Sign in</title></html>", encoding="utf-8")
        (dl_dir / "empty.docx").write_bytes(b"")

        toc = {
            "Modules": [
                {
                    "ModuleId": 10,
                    "Title": "Week 1: Foundations",
                    "Description": {"Html": "<p>Key concept: effective stress.</p>"},
                    "Topics": [
                        {
                            "TopicId": "101",
                            "Title": "Lecture 1 Slides",
                            "TypeIdentifier": "File",
                            "Url": "/content/enforced/10/lec1.pdf",
                        },
                        {
                            "TopicId": "102",
                            "Title": "Broken SSO PDF",
                            "TypeIdentifier": "File",
                            "Url": "/content/enforced/10/sso_broken.pdf",
                        },
                        {
                            "TopicId": "103",
                            "Title": "Empty Lab Doc",
                            "TypeIdentifier": "File",
                            "Url": "/content/enforced/10/empty.docx",
                        },
                        {
                            "TopicId": "104",
                            "Title": "Recording Part 1",
                            "TypeIdentifier": "File",
                            "Url": "/content/enforced/10/recording.mp4",
                        },
                        {
                            "TopicId": "105",
                            "Title": "Assignment 1",
                            "TypeIdentifier": "Link",
                            "DueDate": "2026-12-20T23:59:00Z",
                            "Url": "https://example.edu/a1",
                        },
                    ],
                },
                {
                    "ModuleId": 11,
                    "Title": "Week 2: Consolidation",
                    "Description": {"Html": "<p>Terzaghi 1D theory.</p>"},
                    "Topics": [
                        {
                            "TopicId": "106",
                            "Title": "Subpage 1",
                            "TypeIdentifier": "Html",
                            "inline_html": "<p>Drainage path H_dr.</p>",
                        }
                    ],
                },
            ]
        }
        toc_path = self.tmp / "v020_toc.json"
        toc_path.write_text(json.dumps(toc), encoding="utf-8")

        # Screen 1 pre-download audit
        rc_s1, out_s1 = self._run_cli(["screen-toc", "--course-dir", str(course_dir), "--toc", str(toc_path)])
        self.assertEqual(rc_s1, 0)
        s1 = json.loads(out_s1)
        self.assertEqual(s1["counts"]["video_bookmarked"], 1)
        self.assertEqual(s1["counts"]["eligible_docs"], 4)

        # Ingest with Screen 2 & Screen 3
        rc_in, _ = self._run_cli(["ingest", "--course-dir", str(course_dir), "--toc", str(toc_path), "--downloads-dir", str(dl_dir)])
        self.assertEqual(rc_in, 0)
        _, m1 = course_sync.load_course_state(course_dir)
        self.assertEqual(m1["items"]["101"]["status"], "downloaded")
        self.assertEqual(m1["items"]["102"]["status"], "needs_manual_action")
        self.assertIn("Screen 2", m1["items"]["102"]["notes"])
        self.assertEqual(m1["items"]["103"]["status"], "needs_manual_action")
        self.assertEqual(m1["items"]["104"]["status"], "external_link_logged")
        self.assertFalse(m1["screen_summary"]["passed_all_screens"])
        self.assertTrue((course_dir / "COURSE_INDEX.md").is_file())
        self.assertTrue((course_dir / "notes/summaries/week-1-foundations.md").is_file())
        self.assertTrue((course_dir / "DEADLINES.md").is_file())
        self.assertIn("BEGIN:VCALENDAR", (course_dir / "course.ics").read_text(encoding="utf-8"))

        # Incremental re-sync with EMPTY downloads-dir preserves Week 1 file 101!
        empty_dl = self.tmp / "empty_dl"
        empty_dl.mkdir()
        rc_re, _ = self._run_cli(["ingest", "--course-dir", str(course_dir), "--toc", str(toc_path), "--downloads-dir", str(empty_dl)])
        self.assertEqual(rc_re, 0)
        _, m2 = course_sync.load_course_state(course_dir)
        self.assertEqual(m2["items"]["101"]["status"], "downloaded")
        self.assertEqual(m2["items"]["101"]["local_path"], m1["items"]["101"]["local_path"])

        # Path traversal guard
        self.assertFalse(course_sync.is_primary_local_path("sources/../AGENTS.md"))
        self.assertFalse(course_sync.is_primary_local_path("notes/summaries/x.md"))
        self.assertTrue(course_sync.is_primary_local_path("sources/01-Lectures/L01.pdf"))

        # Bundle NLM pages under pages/_bundled
        rc_b, _ = self._run_cli(["bundle-nlm", "--course-dir", str(course_dir), "--max-sources", "45"])
        self.assertEqual(rc_b, 0)

    def test_profile_init_show_and_init_inheritance(self) -> None:
        prof_path = self.tmp / "profile.json"
        custom_root = self.tmp / "MyCourses"
        with mock.patch.dict(os.environ, {"BRIGHTSPACE_PROFILE_PATH": str(prof_path)}):
            rc_missing, _ = self._run_cli(["profile-show"])
            self.assertEqual(rc_missing, 1)
            rc_p, _ = self._run_cli([
                "profile-init",
                "--name", "Alex",
                "--root", str(custom_root),
                "--study-style", "exam_cram",
                "--drive-enabled",
                "--drive-folder-id", "drv-root-123",
                "--drive-folder-name", "Brightspace Study Hub",
                "--notebooklm-enabled",
                "--lock-mode", "strict_notebooklm",
            ])
            self.assertEqual(rc_p, 0)
            rc_ok, out_show = self._run_cli(["profile-show"])
            self.assertEqual(rc_ok, 0)
            shown = json.loads(out_show)
            self.assertEqual(shown["study_style"], "exam_cram")
            self.assertEqual(shown["drive_folder_id"], "drv-root-123")
            self.assertEqual(shown["drive_folder_name"], "Brightspace Study Hub")

            rc_init, _ = self._run_cli(["init", "--course", "MECH100"])
            self.assertEqual(rc_init, 0)
            cfg, _ = course_sync.load_course_state(custom_root / "MECH100")
            self.assertEqual(cfg["source_lock_mode"], "strict_notebooklm")
            self.assertTrue(cfg["sync"]["notebooklm"]["enabled"])
            self.assertTrue(cfg["sync"]["google_drive"]["enabled"])
            self.assertEqual(cfg["sync"]["google_drive"]["root_folder_id"], "drv-root-123")
            self.assertEqual(cfg["sync"]["google_drive"]["root_folder_name"], "Brightspace Study Hub")
            self.assertIsNone(cfg["sync"]["google_drive"]["folder_id"])

    def test_clean_filename_preserves_a_words_and_unicode_norm_key(self) -> None:
        self.assertEqual(
            course_sync.build_clean_filename(
                "02-Tutorials-Labs",
                "AI Workplace Survey",
                "",
                "AI_Workplace_Survey.xlsx",
                "Tutorial 7",
            ),
            "T07_AI-Workplace-Survey.xlsx",
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "01-Lectures",
                "Activity Sheet",
                "",
                "Activity.pdf",
                "",
            ),
            "L_Activity-Sheet.pdf",
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "05-Unsorted",
                "AllGroups Schedule",
                "",
                "AllGroups.pdf",
                "",
            ),
            "U_AllGroups-Schedule.pdf",
        )
        self.assertEqual(
            course_sync._norm_filename_key("CVG4108-2024-Module-07_\u03b1\u03bb and other examples.pdf"),
            course_sync._norm_filename_key("CVG4108-2024-Module-07__and_other_examples.pdf"),
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "00-Course-Info",
                "Mid-Term Guidelines & Instructions",
                "",
                "guide.docx",
                "",
            ),
            "INFO_Mid-Term-Guidelines-Instructions.docx",
        )

    def test_smart_classification_and_dated_board_renaming(self) -> None:
        self.assertEqual(
            course_sync.classify_material("", "CVG5175.Chalkboard.2026-09-23", "", "CVG5175.Chalkboard.2026-09-23.pdf"),
            "01-Lectures",
        )
        self.assertEqual(
            course_sync.classify_material("", "CVG5175.Workboard.2026-10-14", "", "CVG5175.Workboard.2026-10-14.xlsm"),
            "01-Lectures",
        )
        self.assertEqual(
            course_sync.classify_material("", "Table of Contents", "", "Table of Contents.html"),
            "00-Course-Info",
        )
        self.assertEqual(
            course_sync.classify_material("", "sand_dam", "", "sand_dam.csv"),
            "02-Tutorials-Labs",
        )
        self.assertEqual(
            course_sync.classify_material("", "Sand_Dam", "", "Sand_Dam.gsz"),
            "02-Tutorials-Labs",
        )
        self.assertEqual(
            course_sync.classify_material("", "VBA_IteratingSpreadsheet", "", "VBA_IteratingSpreadsheet.bas"),
            "02-Tutorials-Labs",
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "01-Lectures",
                "CVG5175.Chalkboard.2026-09-23",
                "",
                "CVG5175.Chalkboard.2026-09-23.pdf",
                "",
            ),
            "L_2026-09-23_Chalkboard.pdf",
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "01-Lectures",
                "Lesson_04_FDM.2025",
                "",
                "Lesson_04_FDM.2025.pdf",
                "",
            ),
            "L04_FDM-2025.pdf",
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "01-Lectures",
                "Lesson_04_FDM.2025",
                "Finite Difference Method",
                "Lesson_04_FDM.2025.pdf",
                "",
            ),
            "L04_Finite-Difference-Method-2025.pdf",
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "01-Lectures",
                "Chapter 3",
                "Consolidation Theory",
                "Chapter_03_2026.pdf",
                "",
            ),
            "CH03_Consolidation-Theory-2026.pdf",
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "01-Lectures",
                "CVG5175.Chalkboard.2026-09-23",
                "",
                "CVG5175.Chalkboard.2026-09-23.pdf",
                "",
                parent_anchor="L03",
                sub_index=1,
            ),
            "L03-1_Chalkboard-2026-09-23.pdf",
        )
        self.assertEqual(
            course_sync.build_clean_filename(
                "01-Lectures",
                "Chalkboard 2026-10-07",
                "",
                "Chalkboard_2026-10-07.pdf",
                "",
                parent_anchor="CH03",
                sub_index=1,
            ),
            "CH03-1_Chalkboard-2026-10-07.pdf",
        )

    def test_v030_contentservice_bundle_preservation_drive_guard_and_two_way_nlm(self) -> None:
        course_dir = self._init_course("NLM300")
        cfg_path = course_dir / "course_config.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["source_lock_mode"] = "strict_notebooklm"
        cfg["strictness_level"] = "level_3_locked"
        cfg["sync"]["notebooklm"]["enabled"] = True
        cfg["sync"]["notebooklm"]["notebook_url"] = "https://notebooklm.google.com/notebook/test-300"
        cfg["sync"]["google_drive"]["enabled"] = True
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        dl_dir = self.tmp / "dl300"
        dl_dir.mkdir(parents=True, exist_ok=True)
        make_minimal_pdf(dl_dir / "L01.pdf", title="Lecture 1")
        html_dir = self.tmp / "html300"
        html_dir.mkdir(parents=True, exist_ok=True)
        (html_dir / "p1.html").write_text("<p>Alpha</p>", encoding="utf-8")
        (html_dir / "p2.html").write_text("<p>Beta</p>", encoding="utf-8")

        toc = {
            "Modules": [
                {
                    "ModuleId": 100,
                    "Title": "Week 1",
                    "Description": {"Html": ""},
                    "Modules": [],
                    "Topics": [
                        {
                            "TopicId": "doc-1",
                            "Title": "Lecture 1",
                            "TypeIdentifier": "File",
                            "Url": "/content/L01.pdf",
                        },
                        {
                            "TopicId": "vid-1",
                            "Title": "Recorded Lecture",
                            "TypeIdentifier": "ContentService",
                            "Url": "/d2l/le/content/300/topics/1",
                        },
                        {
                            "TopicId": "p1",
                            "Title": "Note 1",
                            "TypeIdentifier": "File",
                            "Url": "/content/p1.html",
                        },
                        {
                            "TopicId": "p2",
                            "Title": "Note 2",
                            "TypeIdentifier": "File",
                            "Url": "/content/p2.html",
                        },
                    ],
                }
            ]
        }
        toc_path = self.tmp / "toc300.json"
        toc_path.write_text(json.dumps(toc), encoding="utf-8")

        rc_scr, scr_out = self._run_cli(["screen-toc", "--course-dir", str(course_dir), "--toc", str(toc_path)])
        self.assertEqual(rc_scr, 0)
        self.assertEqual(json.loads(scr_out)["counts"]["video_bookmarked"], 1)

        rc_ing, _ = self._run_cli(["ingest", "--course-dir", str(course_dir), "--toc", str(toc_path), "--downloads-dir", str(dl_dir), "--html-dir", str(html_dir)])
        self.assertEqual(rc_ing, 0)
        _, manifest = course_sync.load_course_state(course_dir)
        self.assertEqual(manifest["screen_summary"]["screen1_videos_bookmarked"], 1)
        self.assertEqual(manifest["items"]["vid-1"]["status"], "external_link_logged")

        # Bundle p1+p2, then re-ingest cleanly and confirm ModuleBundle survives
        rc_b, _ = self._run_cli(["bundle-nlm", "--course-dir", str(course_dir), "--max-sources", "45"])
        self.assertEqual(rc_b, 0)
        empty_dl = self.tmp / "empty300"
        empty_dl.mkdir(exist_ok=True)
        rc_ing2, _ = self._run_cli(["ingest", "--course-dir", str(course_dir), "--toc", str(toc_path), "--downloads-dir", str(empty_dl)])
        self.assertEqual(rc_ing2, 0)
        _, m2 = course_sync.load_course_state(course_dir)
        bundles = [tid for tid, it in m2["items"].items() if it.get("type_identifier") == "ModuleBundle"]
        self.assertEqual(len(bundles), 1)

        # Two-way NLM sync + Drive traversal guard
        rc_ms, _ = self._run_cli([
            "mark-synced", "--course-dir", str(course_dir), "--target", "notebooklm",
            "--topic-id", "doc-1", "--remote-id", "nlm_src_1",
        ])
        self.assertEqual(rc_ms, 0)
        _, m3 = course_sync.load_course_state(course_dir)
        self.assertEqual(m3["items"]["doc-1"]["notebooklm_source_id"], "nlm_src_1")

        # Uncheck doc-1 -> pending removal & Sync Pending lock label
        m3["items"]["doc-1"]["active_for_query"] = False
        m3["items"]["evil"] = {
            "topic_id": "evil",
            "local_path": "sources/../course_config.json",
            "sha256": "abc123",
            "active_for_query": False,
            "is_primary_source": False,
        }
        course_sync.save_json_atomic(course_dir / "manifest.json", m3)

        lock_st = course_sync.compute_lock_status(course_dir)
        self.assertEqual(lock_st["pending_nlm_remove_count"], 1)
        self.assertIn("Sync Pending", lock_st["status_label"])

        rc_pl, pl_out = self._run_cli(["sync-plan", "--course-dir", str(course_dir), "--target", "notebooklm"])
        self.assertEqual(rc_pl, 0)
        nlm_pl = json.loads(pl_out)
        self.assertEqual(nlm_pl["remove_count"], 1)
        self.assertEqual(nlm_pl["to_remove"][0]["topic_id"], "doc-1")

        rc_drv, drv_out = self._run_cli(["sync-plan", "--course-dir", str(course_dir), "--target", "google_drive"])
        self.assertEqual(rc_drv, 0)
        self.assertNotIn("evil", [i["topic_id"] for i in json.loads(drv_out)["items"]])

        rc_rm, _ = self._run_cli([
            "mark-synced", "--course-dir", str(course_dir), "--target", "notebooklm",
            "--topic-id", "doc-1", "--removed",
        ])
        self.assertEqual(rc_rm, 0)
        _, m4 = course_sync.load_course_state(course_dir)
        self.assertIsNone(m4["items"]["doc-1"]["notebooklm_synced_sha256"])
        self.assertIsNone(m4["items"]["doc-1"]["notebooklm_source_id"])

        rc_clr, _ = self._run_cli([
            "mark-synced", "--course-dir", str(course_dir), "--target", "notebooklm", "--clear-chat-reset",
        ])
        self.assertEqual(rc_clr, 0)
        cfg_after, _ = course_sync.load_course_state(course_dir)
        self.assertFalse(cfg_after["sync"]["notebooklm"]["sources_dirty_chat_reset_needed"])

    def test_v030_drive_two_bucket_split_quota_telemetry_and_claude_scaffolding(self) -> None:
        course_dir = self._init_course("CLS300")
        cfg_path = course_dir / "course_config.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["sync"]["google_drive"]["enabled"] = True
        cfg["sync"]["notebooklm"]["enabled"] = True
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        # Verify distinct CLAUDE.md, .claude/rules/deliverables.md, and .claude/agents/*.md scaffolded
        self.assertIn("3-Pool Quota Router", (course_dir / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertIn("local_only", (course_dir / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertTrue((course_dir / ".claude" / "rules" / "deliverables.md").is_file())
        for ag in ("brightspace-sync-worker.md", "brightspace-study-prep.md"):
            self.assertTrue((course_dir / ".claude" / "agents" / ag).is_file(), f"Missing {ag}")

        # Verify single-folder Google Drive sync plan
        _, manifest = course_sync.load_course_state(course_dir)
        manifest["items"]["t_pdf"] = {
            "topic_id": "t_pdf", "category": "01-Lectures", "local_path": "sources/01-Lectures/L01_Intro.pdf",
            "sha256": "aaa", "active_for_query": True, "is_primary_source": True, "drive_file_id": None, "drive_synced_sha256": None,
        }
        manifest["items"]["t_md"] = {
            "topic_id": "t_md", "category": "pages", "local_path": "pages/week-1/index.md",
            "sha256": "bbb", "active_for_query": True, "is_primary_source": True, "drive_file_id": None, "drive_synced_sha256": None,
        }
        manifest["items"]["t_xlsx"] = {
            "topic_id": "t_xlsx", "category": "02-Tutorials-Labs", "local_path": "sources/02-Tutorials-Labs/T01_Sheet.xlsx",
            "sha256": "ccc", "active_for_query": False, "is_primary_source": True, "drive_file_id": None, "drive_synced_sha256": None,
        }
        course_sync.save_json_atomic(course_dir / "manifest.json", manifest)

        rc_drv, drv_out = self._run_cli(["sync-plan", "--course-dir", str(course_dir), "--target", "google_drive"])
        self.assertEqual(rc_drv, 0)
        drv = json.loads(drv_out)
        self.assertTrue(drv["single_folder"])
        by_id = {i["topic_id"]: i for i in drv["items"]}
        self.assertEqual(by_id["t_md"]["drive_bucket"], "single_folder")
        self.assertEqual(by_id["t_md"]["drive_upload_name"], "P_week-1_index.md")
        self.assertEqual(by_id["t_xlsx"]["drive_bucket"], "single_folder")
        self.assertEqual(by_id["t_xlsx"]["drive_subpath"], "")

        # Verify record-nlm-usage persists into compute_lock_status
        rc_u, _ = self._run_cli([
            "record-nlm-usage", "--course-dir", str(course_dir), "--five-hour", "12.5", "--weekly", "25.0",
        ])
        self.assertEqual(rc_u, 0)
        lock = course_sync.compute_lock_status(course_dir)
        self.assertEqual(lock["last_usage"]["five_hour_used_pct"], 12.5)
        self.assertEqual(lock["last_usage"]["weekly_used_pct"], 25.0)

    def test_v050_html_zip_extraction_batch_mark_synced_drive_upload_and_claude_agents(self) -> None:
        course_dir = self._init_course("TST500")

        # 1. Verify .claude/agents/ parity files are scaffolded on init
        for agent_file in ("brightspace-sync-worker.md", "brightspace-study-prep.md"):
            self.assertTrue((course_dir / ".claude" / "agents" / agent_file).is_file(), f"Missing {agent_file}")

        # 2. Verify .html.zip unpacks to Markdown while normal .zip stays binary in sources/
        dl_dir = self.tmp / "dl_v050"
        dl_dir.mkdir(parents=True, exist_ok=True)
        html_zip = dl_dir / "lecture_notes.html.zip"
        with zipfile.ZipFile(html_zip, "w") as zf:
            zf.writestr("__MACOSX/._index.html", b"junk")
            zf.writestr("sub/nested.html", "<html><body><p>Nested</p></body></html>")
            zf.writestr("index.html", "<html><body><h1>Week 1 Lesson</h1><p>Core concepts.</p></body></html>")
            zf.writestr("media/lecture.mp4", b"fake-video-blob")

        normal_zip = dl_dir / "starter_code.zip"
        with zipfile.ZipFile(normal_zip, "w") as zf:
            zf.writestr("main.py", "print('hello')\n")

        pdf_file = dl_dir / "intro.pdf"
        make_minimal_pdf(pdf_file, "Intro Slides")

        toc_path = self.tmp / "toc_v050.json"
        toc_data = {
            "Modules": [
                {
                    "Title": "Week 1",
                    "Modules": [],
                    "Topics": [
                        {
                            "TopicId": "501",
                            "Title": "Week 1 Lesson",
                            "TypeIdentifier": "File",
                            "Url": "/content/enforced/lecture_notes.html.zip",
                            "LastModifiedDate": "2026-12-07T00:00:00Z",
                        },
                        {
                            "TopicId": "502",
                            "Title": "Starter Code",
                            "TypeIdentifier": "File",
                            "Url": "/content/enforced/starter_code.zip",
                            "LastModifiedDate": "2026-12-07T00:00:00Z",
                        },
                        {
                            "TopicId": "503",
                            "Title": "Intro Slides",
                            "TypeIdentifier": "File",
                            "Url": "/content/enforced/intro.pdf",
                            "LastModifiedDate": "2026-12-07T00:00:00Z",
                        },
                    ],
                }
            ]
        }
        toc_path.write_text(json.dumps(toc_data), encoding="utf-8")

        rc_ing, _ = self._run_cli([
            "ingest",
            "--course-dir", str(course_dir),
            "--toc", str(toc_path),
            "--downloads-dir", str(dl_dir),
        ])
        self.assertEqual(rc_ing, 0)
        _, manifest = course_sync.load_course_state(course_dir)
        item_html_zip = manifest["items"]["501"]
        self.assertEqual(item_html_zip["status"], "extracted_html")
        self.assertTrue(item_html_zip["local_path"].startswith("pages/"))
        self.assertTrue(item_html_zip["local_path"].endswith(".md"))
        self.assertTrue(item_html_zip["active_for_query"])
        md_text = (course_dir / item_html_zip["local_path"]).read_text(encoding="utf-8")
        self.assertIn("Core concepts.", md_text)
        self.assertNotIn("Nested", md_text)

        item_code_zip = manifest["items"]["502"]
        self.assertEqual(item_code_zip["status"], "downloaded")
        self.assertTrue(item_code_zip["local_path"].startswith("sources/"))
        self.assertTrue(item_code_zip["local_path"].endswith(".zip"))

        # Also test --keep-raw-html-zips on a fresh course
        course_raw = self._init_course("RAW500")
        rc_raw, _ = self._run_cli([
            "ingest",
            "--course-dir", str(course_raw),
            "--toc", str(toc_path),
            "--downloads-dir", str(dl_dir),
            "--keep-raw-html-zips",
        ])
        self.assertEqual(rc_raw, 0)
        _, raw_manifest = course_sync.load_course_state(course_raw)
        self.assertEqual(raw_manifest["items"]["501"]["status"], "downloaded")
        self.assertTrue(raw_manifest["items"]["501"]["local_path"].endswith(".zip"))

        # 3. Verify mark-synced --batch-json updates multiple items + dirty flag
        cfg_path = course_dir / "course_config.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["sync"]["google_drive"]["enabled"] = True
        cfg["sync"]["google_drive"]["folder_id"] = "drv_folder_500"
        cfg["sync"]["notebooklm"]["enabled"] = True
        cfg["sync"]["notebooklm"]["sources_dirty_chat_reset_needed"] = False
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        batch_path = self.tmp / "batch_nlm.json"
        batch_path.write_text(
            json.dumps([
                {"topic_id": "501", "remote_id": "nlm_501"},
                {"topic_id": "503", "remote_id": "nlm_503"},
                {"topic_id": "missing_999", "remote_id": "ignored"},
            ]),
            encoding="utf-8",
        )
        rc_batch, batch_out = self._run_cli([
            "mark-synced",
            "--course-dir", str(course_dir),
            "--target", "notebooklm",
            "--batch-json", str(batch_path),
        ])
        self.assertEqual(rc_batch, 0)
        self.assertIn("Batch updated 2 item(s)", batch_out)
        cfg_after, man_after = course_sync.load_course_state(course_dir)
        self.assertEqual(man_after["items"]["501"]["notebooklm_source_id"], "nlm_501")
        self.assertEqual(man_after["items"]["503"]["notebooklm_source_id"], "nlm_503")
        self.assertTrue(cfg_after["sync"]["notebooklm"]["sources_dirty_chat_reset_needed"])

        # 4. Verify drive-upload handles --max 0 top-level array, skips existing, retries 403, stages P_ name
        existing_pdf_name = Path(man_after["items"]["503"]["local_path"]).name
        state_file = self.tmp / "mock_gdrive_state.json"
        state_file.write_text(json.dumps({"attempts": 0, "uploads": []}), encoding="utf-8")
        mock_py = self.tmp / "mock_gdrive.py"
        mock_py.write_text(
            f"""import json, pathlib, sys
state_p = pathlib.Path({repr(str(state_file))})
state = json.loads(state_p.read_text(encoding='utf-8'))
args = sys.argv[1:]
if args[:2] == ['readonly', 'ls']:
    assert '--max' in args and '0' in args and '--json' in args, args
    print(json.dumps([{{'id': 'existing_drv_503', 'name': {repr(existing_pdf_name)}}}]))
    sys.exit(0)
if args[:2] == ['mutate', 'upload']:
    state['attempts'] += 1
    up_name = pathlib.Path(args[2]).name
    if state['attempts'] == 1:
        state_p.write_text(json.dumps(state), encoding='utf-8')
        sys.stderr.write('Error 403: RATE_LIMIT_EXCEEDED\\n')
        sys.exit(1)
    state['uploads'].append(up_name)
    state_p.write_text(json.dumps(state), encoding='utf-8')
    print(json.dumps({{'id': f'drv_{{up_name}}'}}))
    sys.exit(0)
sys.exit(2)
""",
            encoding="utf-8",
        )
        if os.name == "nt":
            mock_bin = self.tmp / "mock_gdrive.cmd"
            mock_bin.write_text(f'@echo off\n"{sys.executable}" "{mock_py}" %*\n', encoding="utf-8")
        else:
            mock_bin = self.tmp / "mock_gdrive.sh"
            mock_bin.write_text(f'#!/bin/sh\n"{sys.executable}" "{mock_py}" "$@"\n', encoding="utf-8")
            mock_bin.chmod(0o755)

        rc_drv, drv_out = self._run_cli([
            "drive-upload",
            "--course-dir", str(course_dir),
            "--retry-delays", "0,0",
            "--gdrive-bin", str(mock_bin),
        ])
        self.assertEqual(rc_drv, 0, drv_out)
        summary = json.loads(drv_out)
        self.assertEqual(summary["skipped_existing"], 1)
        self.assertEqual(summary["uploaded"], 2)
        self.assertEqual(summary["failed"], 0)
        self.assertEqual(summary["remaining"], 0)

        final_state = json.loads(state_file.read_text(encoding="utf-8"))
        self.assertEqual(final_state["attempts"], 3)  # 1st failed with 403, then 2 succeeded
        self.assertIn("P_week-1_week-1-lesson.md", final_state["uploads"])
        _, final_man = course_sync.load_course_state(course_dir)
        self.assertEqual(final_man["items"]["503"]["drive_file_id"], "existing_drv_503")
        self.assertEqual(final_man["items"]["501"]["drive_file_id"], "drv_P_week-1_week-1-lesson.md")

    def test_v051_claude_plugin_manifests_and_portable_paths(self) -> None:
        root_plugin = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        claude_plugin = json.loads((REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        marketplace = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))

        self.assertEqual(claude_plugin["name"], "brightspace-study-sync")
        self.assertEqual(claude_plugin["version"], root_plugin["version"])
        self.assertTrue((REPO_ROOT / claude_plugin["skills"]).is_dir())
        self.assertTrue((REPO_ROOT / claude_plugin["agents"]).is_dir())
        self.assertTrue((REPO_ROOT / claude_plugin["hooks"]).is_file())
        self.assertNotIn("commands", claude_plugin)

        self.assertEqual(marketplace["name"], "brightspace-study-sync")
        self.assertGreaterEqual(len(marketplace["plugins"]), 1)
        entry = marketplace["plugins"][0]
        self.assertEqual(entry["name"], claude_plugin["name"])
        self.assertNotIn("version", entry)
        self.assertEqual(entry["source"], "./")

        ext_claude_dir = REPO_ROOT / "extensions" / "claude-code" / ".claude"
        self.assertFalse((ext_claude_dir / "commands").exists(), "Retired commands/ directory should be removed")
        claude_skill_files = list((REPO_ROOT / "extensions" / "claude-code" / "skills").glob("*/SKILL.md"))
        agent_files = list((ext_claude_dir / "agents").glob("*.md"))
        self.assertEqual(
            {p.parent.name for p in claude_skill_files},
            {"course-init", "course-ingest", "course-qa", "course-sources"},
        )
        for tmpl in claude_skill_files + agent_files:
            txt = tmpl.read_text(encoding="utf-8")
            self.assertNotIn("~/.gemini/", txt, f"Hardcoded ~/.gemini/ in {tmpl}")
            self.assertNotIn("\u2014", txt, f"Em dash in {tmpl}")
            if "course_sync.py" in txt or "diff_docx.py" in txt or "gemini_refine.py" in txt:
                self.assertIn("${CLAUDE_PLUGIN_ROOT}", txt, f"Missing ${{CLAUDE_PLUGIN_ROOT}} in {tmpl}")

        course_dir = self._init_course("CLD510")
        claude_md = (course_dir / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("/course-init", claude_md)
        self.assertLess(len((course_dir / "AGENTS.md").read_text(encoding="utf-8").splitlines()), 120)
        self.assertLess(len(claude_md.splitlines()), 120)
        self.assertTrue((course_dir / ".claude" / "rules" / "deliverables.md").is_file())
        expected_root = REPO_ROOT.as_posix()
        scaffolded = list((course_dir / ".claude" / "agents").glob("*.md"))
        self.assertEqual(len(scaffolded), len(agent_files))
        for sf in scaffolded:
            txt = sf.read_text(encoding="utf-8")
            self.assertNotIn("~/.gemini/", txt, f"Hardcoded ~/.gemini/ in {sf}")
            self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", txt, f"Unresolved ${{CLAUDE_PLUGIN_ROOT}} in {sf}")
            if "course_sync.py" in txt or "diff_docx.py" in txt or "gemini_refine.py" in txt:
                self.assertIn(expected_root, txt, f"Expected resolved repo root in {sf}")

        for doc_rel in (
            "README.md",
            "extensions/claude-code/CLAUDE.md",
            "CHANGELOG.md",
            "docs/EXTENSIONS.md",
            "docs/MANIFEST_SCHEMA.md",
        ):
            self.assertNotIn("\u2014", (REPO_ROOT / doc_rel).read_text(encoding="utf-8"), f"Em dash in {doc_rel}")

    def test_v052_gemini_refine_packager_truncation_bare_triggers_state_and_claude_fallback(self) -> None:
        course_dir = self._init_course("GEM520")
        self.assertIn(".brightspace-sync", course_sync.NOTEBOOKLM_FORBIDDEN_PATHS)
        self.assertIn(".brightspace-sync/", (course_dir / ".gitignore").read_text(encoding="utf-8"))

        long_output = "HEAD-START\n" + ("middle line content for trimming test\n" * 80) + "TAIL-END"
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = gemini_refine.main(
                [
                    "package",
                    "--workspace",
                    str(course_dir),
                    "--allow-outside-workspace",
                    "--comments",
                    "Tighten intro and add verification",
                    "--output-text",
                    long_output,
                    "--mode",
                    "continue",
                    "--triggers",
                    "`/plan`,\"/ponytail-review\",'@match-my-writing-style'",
                    "--max-chars",
                    "420",
                ]
            )
        self.assertEqual(rc, 0)
        pkg = json.loads(buf.getvalue())
        self.assertTrue(pkg["truncated"])
        self.assertGreater(pkg["omitted_chars"], 0)
        self.assertIn("HEAD-START", pkg["handoff_packet"])
        self.assertIn("TAIL-END", pkg["handoff_packet"])
        self.assertEqual(pkg["triggers"], ["/plan", "/ponytail-review", "@match-my-writing-style"])
        self.assertIn("/plan /ponytail-review @match-my-writing-style", pkg["handoff_packet"])
        self.assertTrue(Path(pkg["handoff_path"]).is_file())
        self.assertTrue(Path(pkg["history_path"]).is_file())

        wrapped_reply = "```\n`/plan` \"/ponytail-review\" '@match-my-writing-style'\nUpdate the intro and run tests.\n```"
        sanitized = gemini_refine.sanitize_returned_prompt(wrapped_reply)
        self.assertEqual(
            sanitized,
            "/plan /ponytail-review @match-my-writing-style\nUpdate the intro and run tests.",
        )
        check_ok = gemini_refine.validate_bare_triggers(
            sanitized, ["/plan", "/ponytail-review", "@match-my-writing-style"]
        )
        self.assertTrue(check_ok["valid"])
        check_bad = gemini_refine.validate_bare_triggers("Run `/plan` now", ["/plan"])
        self.assertFalse(check_bad["valid"])
        self.assertEqual(check_bad["wrapped_tokens"], ["`/plan`"])

        with contextlib.redirect_stdout(io.StringIO()) as rec_buf:
            rc_rec = gemini_refine.main(
                [
                    "record-response",
                    "--workspace",
                    str(course_dir),
                    "--allow-outside-workspace",
                    "--entry-id",
                    pkg["entry_id"],
                    "--response-text",
                    wrapped_reply,
                    "--thread-url",
                    "https://gemini.google.com/app/thread-abc123",
                ]
            )
        self.assertEqual(rc_rec, 0)
        rec = json.loads(rec_buf.getvalue())
        self.assertTrue(rec["bare_trigger_check"]["valid"])
        self.assertEqual(rec["state"]["thread_url"], "https://gemini.google.com/app/thread-abc123")
        self.assertEqual(rec["state"]["status"], "prompt_ready")

        reloaded = gemini_refine.load_gemini_state(course_dir)
        self.assertEqual(reloaded["thread_url"], "https://gemini.google.com/app/thread-abc123")
        self.assertEqual(reloaded["last_prompt"], sanitized)
        history = gemini_refine.list_refinement_history(course_dir)
        self.assertEqual(len(history), 1)
        self.assertTrue(history[0]["has_prompt"])

        # New chat mode clears pinned thread_url for fresh session.
        with contextlib.redirect_stdout(io.StringIO()) as new_buf:
            gemini_refine.main(
                [
                    "package",
                    "--workspace",
                    str(course_dir),
                    "--allow-outside-workspace",
                    "--comments",
                    "Start fresh topic",
                    "--mode",
                    "new",
                ]
            )
        new_pkg = json.loads(new_buf.getvalue())
        self.assertEqual(new_pkg["session_mode"], "new")
        self.assertEqual(new_pkg["thread_url"], "")

        # Non-course workspace Claude Code fallback (--claude-fallback)
        plain_dir = self.tmp / "plain_repo"
        plain_dir.mkdir(parents=True, exist_ok=True)
        delegate = getattr(gemini_refine, "_MODULE", gemini_refine)
        with (
            mock.patch.object(gemini_refine, "try_copy_to_clipboard", return_value=True),
            mock.patch.object(delegate, "try_copy_to_clipboard", return_value=True),
        ):
            with contextlib.redirect_stdout(io.StringIO()) as fb_buf:
                rc_fb = gemini_refine.main(
                    [
                        "package",
                        "--workspace",
                        str(plain_dir),
                        "--allow-outside-workspace",
                        "--comments",
                        "Refine section 2",
                        "--claude-fallback",
                        "--copy",
                    ]
                )
        self.assertEqual(rc_fb, 0)
        fb = json.loads(fb_buf.getvalue())
        self.assertTrue(fb["claude_fallback"])
        self.assertTrue(fb["copied_to_clipboard"])
        self.assertEqual(fb["status"], "fallback_local")
        self.assertTrue((plain_dir / ".brightspace-sync" / "gemini_state.json").is_file())

    def test_v053_notion_plan_deadlines_and_idempotent_mark_synced(self) -> None:
        c1 = self._init_course("NOT530")
        dl_dir = self.tmp / "v053_dl"
        dl_dir.mkdir(parents=True, exist_ok=True)
        make_minimal_pdf(dl_dir / "lec1.pdf", title="Week 1 Intro")
        make_minimal_pdf(dl_dir / "assign1.pdf", title="Assignment 1 Brief")

        toc = {
            "Modules": [
                {
                    "ModuleId": 1,
                    "Title": "Week 1: Foundations",
                    "Topics": [
                        {
                            "TopicId": "901",
                            "Title": "Lecture 1",
                            "TypeIdentifier": "File",
                            "Url": "/content/enforced/1/lec1.pdf",
                        },
                        {
                            "TopicId": "902",
                            "Title": "Assignment 1 Brief",
                            "TypeIdentifier": "File",
                            "DueDate": "2026-12-18T23:59:00Z",
                            "Url": "/content/enforced/1/assign1.pdf",
                        },
                        {
                            "TopicId": "903",
                            "Title": "Quiz 1",
                            "TypeIdentifier": "Quiz",
                            "DueDate": "2026-12-15T23:59:00Z",
                            "Url": "/d2l/lms/quizzing/quiz_903",
                        },
                        {
                            "TopicId": "904",
                            "Title": "Final Assessment",
                            "TypeIdentifier": "Exam",
                            "Url": "/d2l/lms/quizzing/exam_904",
                        },
                    ],
                }
            ]
        }
        toc_path = self.tmp / "v053_toc.json"
        toc_path.write_text(json.dumps(toc), encoding="utf-8")

        rc_in, _ = self._run_cli(
            ["ingest", "--course-dir", str(c1), "--toc", str(toc_path), "--downloads-dir", str(dl_dir)]
        )
        self.assertEqual(rc_in, 0)

        # DEADLINES.md includes dated Quiz [Assessment] while manifest & NotebookLM keep it strictly blocked
        deadlines_txt = (c1 / "DEADLINES.md").read_text(encoding="utf-8")
        self.assertIn("Quiz 1 [Assessment]", deadlines_txt)
        self.assertIn("Assignment 1 Brief", deadlines_txt)
        _, m1 = course_sync.load_course_state(c1)
        self.assertEqual(m1["items"]["903"]["status"], "excluded_assessment")
        self.assertFalse(m1["items"]["903"]["is_primary_source"])
        self.assertFalse(m1["items"]["903"]["active_for_query"])
        self.assertEqual(m1["items"]["903"]["due_date"], "2026-12-15T23:59:00Z")

        # Profile persists Notion Hub IDs & theme, and newly initialized course inherits enabled flag
        rc_pi, _ = self._run_cli(
            [
                "profile-init",
                "--notion-enabled",
                "--notion-hub-id",
                "hub_abc",
                "--notion-hub-url",
                "https://app.notion.com/p/hub_abc",
                "--notion-courses-ds-id",
                "cds_1",
                "--notion-modules-ds-id",
                "mds_1",
                "--notion-deadlines-ds-id",
                "dds_1",
                "--notion-theme",
                "swamp_frog",
                "--notion-term",
                "Fall 2026",
            ]
        )
        self.assertEqual(rc_pi, 0)
        c2 = self._init_course("NOT531")
        cfg2, _ = course_sync.load_course_state(c2)
        self.assertTrue(cfg2["sync"]["notion"]["enabled"])

        # notion-plan aggregates courses, modules, and dated + undated assessments
        rc_np, out_np = self._run_cli(["notion-plan", "--courses-root", str(self.root)])
        self.assertEqual(rc_np, 0)
        plan = json.loads(out_np)
        self.assertEqual(plan["course_count"], 2)
        self.assertEqual(plan["profile_notion"]["notion_theme"], "swamp_frog")
        self.assertEqual(plan["profile_notion"]["notion_hub_page_id"], "hub_abc")
        titles = {a["title"]: a for a in plan["assessments"]}
        self.assertIn("Quiz 1", titles)
        self.assertIn("Final Assessment", titles)
        self.assertIn("Assignment 1 Brief", titles)
        self.assertIsNone(titles["Final Assessment"]["due_date"])
        self.assertEqual(titles["Final Assessment"]["assessment_type"], "Final Assessment")
        self.assertEqual(plan["pending_assessment_count"], 3)

        # mark-synced --target notion records course page and item fingerprints idempotently
        batch_file = self.tmp / "notion_batch.json"
        batch_file.write_text(
            json.dumps(
                [
                    {"topic_id": "902", "remote_id": "np_902"},
                    {"topic_id": "903", "remote_id": "np_903"},
                    {"topic_id": "904", "remote_id": "np_904"},
                ]
            ),
            encoding="utf-8",
        )
        rc_ms, _ = self._run_cli(
            [
                "mark-synced",
                "--course-dir",
                str(c1),
                "--target",
                "notion",
                "--course-page-id",
                "cpage_530",
                "--course-page-url",
                "https://app.notion.com/p/cpage_530",
                "--batch-json",
                str(batch_file),
            ]
        )
        self.assertEqual(rc_ms, 0)
        cfg1_after, m1_after = course_sync.load_course_state(c1)
        self.assertEqual(cfg1_after["sync"]["notion"]["course_page_id"], "cpage_530")
        self.assertEqual(m1_after["items"]["904"]["notion_page_id"], "np_904")
        self.assertTrue(bool(m1_after["items"]["904"]["notion_synced_sha256"]))

        rc_np2, out_np2 = self._run_cli(["notion-plan", "--courses-root", str(self.root)])
        self.assertEqual(rc_np2, 0)
        plan2 = json.loads(out_np2)
        self.assertEqual(plan2["pending_assessment_count"], 0)

        # Zero em dashes across new and updated v0.5.3 docs/skills/scripts
        for rel in (
            "scripts/course_sync.py",
            "skills/notion-hub/SKILL.md",
            "skills/brightspace-sync/SKILL.md",
            "skills/setup/SKILL.md",
            "rules/AGENTS.md",
            "docs/MANIFEST_SCHEMA.md",
            "README.md",
            "CHANGELOG.md",
        ):
            self.assertNotIn("\u2014", (REPO_ROOT / rel).read_text(encoding="utf-8"), f"Em dash in {rel}")

    def test_v054_ponytail_companion_workspace_scope_and_handoff_header(self) -> None:
        plugins_root = self.tmp / "plugins"
        (plugins_root / "agy-fast").mkdir(parents=True)
        (plugins_root / "usage-monitor").mkdir(parents=True)

        missing_ponytail = gemini_refine.detect_companion_plugins(plugins_root)
        self.assertEqual(
            missing_ponytail,
            {"ponytail": False, "agy-fast": True, "usage-monitor": True},
        )
        state_no_ponytail = gemini_refine.default_gemini_state(ponytail_installed=False)
        self.assertNotIn("/ponytail-review", state_no_ponytail["default_triggers"])
        self.assertIn("/plan", state_no_ponytail["default_triggers"])

        (plugins_root / "ponytail").mkdir(parents=True)
        with_ponytail = gemini_refine.detect_companion_plugins(plugins_root)
        self.assertTrue(with_ponytail["ponytail"])
        state_with_ponytail = gemini_refine.default_gemini_state(ponytail_installed=True)
        self.assertIn("/ponytail-review", state_with_ponytail["default_triggers"])

        # Workspace scope detection: course folder, nested subfolder, OneDrive course, main repo, unrelated dir
        c1 = self._init_course("CVG5175")
        nested_course = c1 / "sources" / "01-Lectures"
        nested_course.mkdir(parents=True, exist_ok=True)
        self.assertEqual(gemini_refine.detect_workspace_scope(c1)["scope"], "course_folder")
        self.assertEqual(gemini_refine.detect_workspace_scope(nested_course)["scope"], "course_folder")

        onedrive_course = self.tmp / "OneDrive" / "CVG5175_Project"
        onedrive_course.mkdir(parents=True)
        (onedrive_course / "course_config.json").write_text(
            json.dumps({"course_code": "CVG5175", "course_title": "Geotech"}),
            encoding="utf-8",
        )
        onedrive_scope = gemini_refine.detect_workspace_scope(onedrive_course)
        self.assertEqual(onedrive_scope["scope"], "course_folder")
        self.assertEqual(onedrive_scope["course_code"], "CVG5175")

        fake_repo = self.tmp / "Brightspace Link to Antigravity"
        (fake_repo / "scripts").mkdir(parents=True)
        (fake_repo / "plugin.json").write_text(
            json.dumps({"name": "brightspace-study-sync", "version": "0.5.4"}),
            encoding="utf-8",
        )
        self.assertEqual(gemini_refine.detect_workspace_scope(fake_repo)["scope"], "main_plugin_repo")
        self.assertEqual(
            gemini_refine.detect_workspace_scope(fake_repo / "scripts")["scope"],
            "main_plugin_repo",
        )

        unrelated = self.tmp / "random_notes"
        unrelated.mkdir(parents=True)
        (unrelated / "plugin.json").write_text(json.dumps({"name": "other-plugin"}), encoding="utf-8")
        out_scope = gemini_refine.detect_workspace_scope(unrelated)
        self.assertEqual(out_scope["scope"], "out_of_folder")
        self.assertEqual(out_scope["label"], "Quick Refine (No Folder Context)")

        # Handoff packet header includes agy-prompt-refiner skill ping, bare rules, and Quick Refine mode
        quick_pkg = gemini_refine.build_handoff_packet(
            comments="Tighten paragraph 2",
            agy_output="Draft text",
            workspace_dir=None,
            triggers=["/plan", "@match-my-writing-style"],
        )
        self.assertIn("agy-prompt-refiner", quick_pkg["packet"])
        self.assertIn("NO backticks and NO quotation marks", quick_pkg["packet"])
        self.assertIn("Context: Quick Refine (No Folder Context)", quick_pkg["packet"])

        # Manifest versions and zero em dashes across v0.7.3 files
        for mf in ("plugin.json", ".claude-plugin/plugin.json"):
            data = json.loads((REPO_ROOT / mf).read_text(encoding="utf-8"))
            self.assertEqual(data["version"], "0.8.1")
        mkt = json.loads((REPO_ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(mkt["name"], "brightspace-study-sync")
        self.assertNotIn("version", mkt["plugins"][0])

        for rel in (
            "scripts/gemini_refine.py",
            "scripts/study_panel_mcp.py",
            "scripts/strictness.py",
            "scripts/instructions_builder.py",
            "scripts/research_pipeline.py",
            "skills/setup/SKILL.md",
            "skills/gemini-refine/SKILL.md",
            "rules/AGENTS.md",
            "docs/EXTENSIONS.md",
            "README.md",
            "CHANGELOG.md",
            "ui/src/index.html",
            "ui/src/panel.js",
        ):
            self.assertNotIn("\u2014", (REPO_ROOT / rel).read_text(encoding="utf-8"), f"Em dash in {rel}")

    def test_v060_strictness_instructions_lti_timeout_and_cli_parity(self) -> None:
        # 1. Legacy strictness migration (all 4 cases + idempotency + downgrade guard)
        c_strict_ok = course_sync.migrate_strictness_config({
            "source_lock_mode": "strict_notebooklm",
            "sync": {"notebooklm": {"enabled": True, "notebook_url": "https://notebooklm.google.com/notebook/1"}},
        })
        self.assertEqual(c_strict_ok["strictness_level"], "level_3_locked")
        self.assertEqual(c_strict_ok["strictness_migrated_from"], "strict_notebooklm")
        self.assertEqual(course_sync.migrate_strictness_config(c_strict_ok), c_strict_ok)

        c_strict_nourl = course_sync.migrate_strictness_config({
            "source_lock_mode": "strict_notebooklm",
            "sync": {"notebooklm": {"enabled": True, "notebook_url": ""}},
        })
        self.assertEqual(c_strict_nourl["strictness_level"], "level_2_research")

        c_hybrid = course_sync.migrate_strictness_config({"source_lock_mode": "local_and_notebooklm"})
        self.assertEqual(c_hybrid["strictness_level"], "level_2_research")

        c_local = course_sync.migrate_strictness_config({})
        self.assertEqual(c_local["strictness_level"], "level_1_open")

        _, err_downgrade = course_sync.set_strictness_level(c_strict_ok, "level_2_research")
        self.assertIsNotNone(err_downgrade)
        downgraded, err_ok = course_sync.set_strictness_level(
            c_strict_ok, "level_2_research", provenance_loss_confirmed=True
        )
        self.assertIsNone(err_ok)
        self.assertEqual(downgraded["strictness_level"], "level_2_research")
        self.assertTrue(downgraded["provenance_loss_confirmed"])

        # 2. <= 9500-char Configure Chat priority trimming (Protected Core preserved, Style trimmed before/after AGENTS)
        course_dir = self._init_course("STR600")
        (course_dir / "style-guides" / "style.md").write_text(("Paragraph style note.\n\n" * 350), encoding="utf-8")
        (course_dir / "AGENTS.md").write_text(("Extra workspace note.\n\n" * 250), encoding="utf-8")
        bundle = course_sync.write_custom_instructions_file(course_dir)
        self.assertLessEqual(bundle["char_count"], 9500)
        self.assertIn(course_sync.HARD_STOP_BANNER_L2, bundle["instructions"])
        self.assertIn(course_sync.HARD_STOP_BANNER_L3, bundle["instructions"])
        self.assertIn("GNG5301", bundle["instructions"])
        self.assertIn("ITD7100", bundle["instructions"])
        self.assertIn("Wikipedia Rule", bundle["instructions"])
        self.assertTrue(bundle["drift_detected"])
        synced_bundle = course_sync.write_custom_instructions_file(course_dir, mark_synced=True)
        self.assertFalse(synced_bundle["drift_detected"])

        # 3. LTI assessment exclusions keep Kaltura lecture media intact
        self.assertTrue(course_sync._is_excluded_assessment("Link", "https://www.gradescope.com/courses/1"))
        self.assertTrue(course_sync._is_excluded_assessment("Link", "https://app.crowdmark.com/sign-in"))
        self.assertTrue(course_sync._is_excluded_assessment("LtiLink", "/d2l/lti/launch?id=5", title="Midterm Exam Quiz"))
        self.assertFalse(course_sync._is_excluded_assessment("LtiLink", "https://uottawa.mediaspace.kaltura.com/lti/launch", title="Week 2 Lecture Recording"))

        # 4. New CLI parity subcommands & studio traversal cap
        rc_s, out_s = self._run_cli(["status", "--course-dir", str(course_dir), "--json"])
        self.assertEqual(rc_s, 0)
        self.assertEqual(json.loads(out_s)["courses"][0]["strictness_level"], "level_1_open")

        rc_st, out_st = self._run_cli(["strictness", "--course-dir", str(course_dir), "--set", "level_3_locked"])
        self.assertEqual(rc_st, 0)
        self.assertFalse(json.loads(out_st)["met"])

        rc_src, out_src = self._run_cli(["sources", "--course-dir", str(course_dir), "list"])
        self.assertEqual(rc_src, 0)
        self.assertIn("groups", json.loads(out_src))

        rc_inst, out_inst = self._run_cli(["instructions", "--course-dir", str(course_dir), "status"])
        self.assertEqual(rc_inst, 0)
        self.assertLessEqual(json.loads(out_inst)["char_count"], 9500)

        (course_dir / "notes" / "study-sets" / "note.md").write_text("# Study Note", encoding="utf-8")
        rc_stl, out_stl = self._run_cli(["studio", "--course-dir", str(course_dir), "list"])
        self.assertEqual(rc_stl, 0)
        self.assertEqual(len(json.loads(out_stl)["outputs"]), 1)
        rc_bad_studio, _ = self._run_cli(["studio", "--course-dir", str(course_dir), "read", "--rel-path", "../../course_config.json"])
        self.assertEqual(rc_bad_studio, 2)

        # 5. drive-upload handles gdrive timeout cleanly
        cfg, man = course_sync.load_course_state(course_dir)
        cfg["sync"]["google_drive"]["enabled"] = True
        cfg["sync"]["google_drive"]["folder_id"] = "drv_t"
        course_sync.save_json_atomic(course_dir / "course_config.json", cfg)
        (course_dir / "sources" / "01-Lectures" / "L01.pdf").write_bytes(b"%PDF-1.4\n")
        man["items"]["t_timeout"] = {
            "topic_id": "t_timeout", "category": "01-Lectures",
            "local_path": "sources/01-Lectures/L01.pdf", "sha256": "abc",
            "active_for_query": True, "is_primary_source": True,
        }
        course_sync.save_json_atomic(course_dir / "manifest.json", man)
        import subprocess as _sp
        with mock.patch("subprocess.run", side_effect=_sp.TimeoutExpired(cmd="gdrive", timeout=60)):
            rc_to = course_sync.main(["drive-upload", "--course-dir", str(course_dir)])
            self.assertEqual(rc_to, 1)

    def test_ingest_from_dir_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            course_dir = root / "CVG4150"
            rc_init = course_sync.main([
                "init", "--course", "CVG4150", "--title", "Highway Eng",
                "--root", str(root),
            ])
            self.assertEqual(rc_init, 0)
            unzipped = root / "unzipped_toc"
            (unzipped / "Week 1 Lectures").mkdir(parents=True)
            (unzipped / "Week 1 Lectures" / "Lecture_01.pdf").write_bytes(b"%PDF-1.4\nhello")
            (unzipped / "Quizzes").mkdir(parents=True)
            (unzipped / "Quizzes" / "Quiz_1.pdf").write_bytes(b"%PDF-1.4\nquiz")
            rc = course_sync.main([
                "ingest", "--course-dir", str(course_dir), "--from-dir", str(unzipped),
            ])
            self.assertEqual(rc, 0)
            _, man = course_sync.load_course_state(course_dir)
            statuses = {item["title"]: item["status"] for item in man["items"].values()}
            self.assertEqual(statuses.get("Lecture 01"), "downloaded")
            self.assertEqual(statuses.get("Quiz 1"), "downloaded")


if __name__ == "__main__":
    unittest.main()
