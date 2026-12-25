#!/usr/bin/env python3
"""Stress, concurrency, archive, offline, and adversarial security E2E tests for v0.7.5."""

from __future__ import annotations

import concurrent.futures
import http.client
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import study_panel_mcp  # noqa: E402

VALID_EXT_ORIGIN = "chrome-extension://abcdefghijklmnopabcdefghijklmnop"


def _http_request(
    port: int,
    method: str,
    path: str,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        hdrs = dict(headers or {})
        if body is not None and "Content-Length" not in hdrs:
            hdrs["Content-Length"] = str(len(body))
        conn.request(method, path, body=body, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_headers, data
    finally:
        conn.close()


def _find_closed_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class StressAndSecurityE2ETests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.courses_root = self.tmp_path / "courses"
        self.downloads_dir = self.tmp_path / "downloads"
        self.token_path = self.tmp_path / "extension_token.json"
        self.outside_dir = self.tmp_path / "outside"
        self.profile_path = self.tmp_path / "user_profile.json"
        self.courses_root.mkdir(parents=True, exist_ok=True)
        self.downloads_dir.mkdir(parents=True, exist_ok=True)
        self.outside_dir.mkdir(parents=True, exist_ok=True)

        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "BRIGHTSPACE_COURSES_ROOT": str(self.courses_root),
                "BSS_DOWNLOADS_DIR": str(self.downloads_dir),
                "BSS_EXTENSION_TOKEN_PATH": str(self.token_path),
            },
            clear=False,
        )
        self.env_patch.start()
        self.profile_patch = mock.patch.object(
            study_panel_mcp,
            "load_user_profile",
            return_value={"courses_root": str(self.courses_root), "downloads_dir": str(self.downloads_dir)},
        )
        self.save_profile_patch = mock.patch.object(
            study_panel_mcp,
            "save_user_profile",
            return_value=None,
        )
        self.profile_patch.start()
        self.save_profile_patch.start()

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
        self.save_profile_patch.stop()
        self.profile_patch.stop()
        self.env_patch.stop()
        self.tmp.cleanup()

    def _auth_headers(self, origin: str = VALID_EXT_ORIGIN) -> dict[str, str]:
        hdrs = {
            "Content-Type": "application/json",
            "X-BSS-Extension-Token": self.ext_token,
        }
        if origin:
            hdrs["Origin"] = origin
        return hdrs

    def _make_pdf(self, directory: Path, name: str, tag: str) -> Path:
        p = directory / name
        content = f"%PDF-1.4\n% BSS stress fixture {tag}\n1 0 obj<<>>endobj\n%%EOF\n".encode("utf-8")
        p.write_bytes(content)
        return p

    def test_concurrent_same_course_imports_zero_lost_entries(self) -> None:
        count = 12
        files = [self._make_pdf(self.downloads_dir, f"lecture_{i:02d}.pdf", f"same-{i}") for i in range(count)]

        def post_one(idx_path: tuple[int, Path]) -> tuple[int, dict]:
            idx, fp = idx_path
            payload = {
                "file_path": str(fp),
                "source_url": f"https://demo.brightspace.com/d2l/le/content/1001/download/{idx}",
                "org_unit_id": "1001",
                "course_code": "CVG5001",
                "course_title": "CVG5001 Geotechnical Stress Lab",
                "module_title": "Week 1 Lectures",
                "topic_title": f"Lecture {idx}",
            }
            status, _, data = _http_request(
                self.port,
                "POST",
                "/api/extension/import",
                body=json.dumps(payload).encode("utf-8"),
                headers=self._auth_headers(),
            )
            return status, json.loads(data.decode("utf-8"))

        with concurrent.futures.ThreadPoolExecutor(max_workers=count) as pool:
            results = list(pool.map(post_one, enumerate(files)))

        for status, body in results:
            self.assertEqual(status, 200, f"Unexpected failure: {body}")
            self.assertEqual(body.get("status"), "imported")

        course_dir = self.courses_root / "CVG5001"
        manifest = json.loads((course_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest.get("items", {})), count)
        for fp in files:
            self.assertTrue(fp.is_file(), f"Downloads source file disappeared: {fp}")

    def test_concurrent_cross_course_imports_16_courses(self) -> None:
        course_count = 16
        jobs = []
        for i in range(course_count):
            fp = self._make_pdf(self.downloads_dir, f"course_{i:02d}_syllabus.pdf", f"cross-{i}")
            jobs.append((i, fp))

        def post_one(job: tuple[int, Path]) -> tuple[int, dict]:
            i, fp = job
            code = f"ENG{2000 + i}"
            payload = {
                "file_path": str(fp),
                "source_url": f"https://demo.brightspace.com/d2l/le/content/{5000 + i}/download/1",
                "org_unit_id": str(5000 + i),
                "course_code": code,
                "course_title": f"{code} Course {i}",
                "module_title": "Syllabus",
                "topic_title": "Course Outline",
            }
            status, _, data = _http_request(
                self.port,
                "POST",
                "/api/extension/import",
                body=json.dumps(payload).encode("utf-8"),
                headers=self._auth_headers(),
            )
            return status, json.loads(data.decode("utf-8"))

        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(post_one, jobs))

        for status, body in results:
            self.assertEqual(status, 200, f"Unexpected failure: {body}")
            self.assertEqual(body.get("status"), "imported")

        for i in range(course_count):
            cdir = self.courses_root / f"ENG{2000 + i}"
            self.assertTrue((cdir / "manifest.json").is_file())
            manifest = json.loads((cdir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(manifest.get("items", {})), 1)

    def test_sha256_duplicate_idempotency_preserves_downloads(self) -> None:
        fp1 = self._make_pdf(self.downloads_dir, "week2_notes.pdf", "dup-identical-content")
        fp2 = self.downloads_dir / "week2_notes (1).pdf"
        shutil.copy2(fp1, fp2)

        payload1 = {
            "file_path": str(fp1),
            "source_url": "https://demo.brightspace.com/d2l/le/content/3001/download/10",
            "org_unit_id": "3001",
            "course_code": "MAT3001",
            "module_title": "Week 2",
            "topic_title": "Notes",
        }
        payload2 = dict(payload1, file_path=str(fp2))

        st1, _, d1 = _http_request(self.port, "POST", "/api/extension/import", json.dumps(payload1).encode(), self._auth_headers())
        st2, _, d2 = _http_request(self.port, "POST", "/api/extension/import", json.dumps(payload2).encode(), self._auth_headers())

        b1 = json.loads(d1.decode())
        b2 = json.loads(d2.decode())
        self.assertEqual(st1, 200)
        self.assertEqual(b1["status"], "imported")
        self.assertEqual(st2, 200)
        self.assertEqual(b2["status"], "duplicate_skipped")
        self.assertTrue(b2["duplicate_skipped"])
        self.assertTrue(fp1.is_file())
        self.assertTrue(fp2.is_file())

        stored = list((self.courses_root / "MAT3001" / "sources").rglob("*.pdf"))
        self.assertEqual(len(stored), 1)

    def test_zip_nested_unicode_zip_slip_symlink_and_corrupt(self) -> None:
        # 1. Nested folders + Unicode filenames
        good_zip = self.downloads_dir / "CHEM1001_TOC.zip"
        with zipfile.ZipFile(good_zip, "w") as zf:
            zf.writestr("Week 1/Module_Ete/Resume_Cafe_\u00e9\u00e0.txt", "Unicode lecture notes.")
            zf.writestr("Week 1/Nested/Sub/Lab_Guide.md", "# Lab Guide\n")

        st, _, data = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            json.dumps({
                "file_path": str(good_zip),
                "source_url": "https://demo.brightspace.com/d2l/le/content/4001/downloads/toc",
                "course_code": "CHEM1001",
            }).encode("utf-8"),
            self._auth_headers(),
        )
        body = json.loads(data.decode("utf-8"))
        self.assertEqual(st, 200, body)
        self.assertEqual(body.get("extracted_count"), 2)

        # 2. Zip-Slip rejection
        slip_zip = self.downloads_dir / "slip.zip"
        with zipfile.ZipFile(slip_zip, "w") as zf:
            zf.writestr("../../evil.txt", "pwned")
        st_slip, _, data_slip = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            json.dumps({"file_path": str(slip_zip), "course_code": "SLIPTEST"}).encode("utf-8"),
            self._auth_headers(),
        )
        self.assertEqual(st_slip, 400, data_slip.decode("utf-8"))
        self.assertFalse((self.tmp_path / "evil.txt").exists())

        # 3. ZIP symlink entry rejection
        sym_zip = self.downloads_dir / "symlink.zip"
        with zipfile.ZipFile(sym_zip, "w") as zf:
            zi = zipfile.ZipInfo("link_to_etc")
            zi.create_system = 3  # Unix
            zi.external_attr = (0o120777 << 16)
            zf.writestr(zi, "/etc/passwd")
        st_sym, _, data_sym = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            json.dumps({"file_path": str(sym_zip), "course_code": "SYMTEST"}).encode("utf-8"),
            self._auth_headers(),
        )
        self.assertEqual(st_sym, 400, data_sym.decode("utf-8"))

        # 4. Corrupt ZIP graceful error
        bad_zip = self.downloads_dir / "corrupt.zip"
        bad_zip.write_bytes(b"NOT A REAL ZIP FILE AT ALL")
        st_bad, _, data_bad = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            json.dumps({"file_path": str(bad_zip), "course_code": "BADZIP"}).encode("utf-8"),
            self._auth_headers(),
        )
        self.assertEqual(st_bad, 400, data_bad.decode("utf-8"))

    def test_offline_server_refused_cleanly(self) -> None:
        closed_port = _find_closed_port()
        with self.assertRaises((ConnectionRefusedError, OSError)):
            _http_request(
                closed_port,
                "GET",
                "/api/extension/status",
                headers={"X-BSS-Extension-Token": self.ext_token},
                timeout=2.0,
            )

    def test_adversarial_security_matrix(self) -> None:
        valid_pdf = self._make_pdf(self.downloads_dir, "safe_lecture.pdf", "sec-check")
        outside_pdf = self._make_pdf(self.outside_dir, "secret.pdf", "outside-secret")

        # 0. Unauthenticated HTTP does not leak extension pair token
        st_health, _, d_health = _http_request(self.port, "GET", "/api/health")
        self.assertEqual(st_health, 200)
        self.assertNotIn(self.ext_token, d_health.decode("utf-8"))
        st_root, _, d_root = _http_request(self.port, "GET", "/")
        self.assertEqual(st_root, 200)
        self.assertNotIn(self.ext_token, d_root.decode("utf-8"))

        # 1. Valid status check reports actual bound port
        st_ok, h_ok, d_ok = _http_request(
            self.port,
            "GET",
            "/api/extension/status",
            headers={"Origin": VALID_EXT_ORIGIN, "X-BSS-Extension-Token": self.ext_token},
        )
        self.assertEqual(st_ok, 200)
        self.assertEqual(h_ok.get("access-control-allow-origin"), VALID_EXT_ORIGIN)
        self.assertEqual(json.loads(d_ok.decode())["port"], self.port)

        # 2. build_state() reports active HTTP port
        st_meta = study_panel_mcp._extension_bridge_meta()
        self.assertEqual(st_meta["port"], self.port)

        # 3. OPTIONS preflight matrix
        st_opt_ok, h_opt_ok, _ = _http_request(
            self.port, "OPTIONS", "/api/extension/import", headers={"Origin": VALID_EXT_ORIGIN}
        )
        self.assertEqual(st_opt_ok, 204)
        self.assertEqual(h_opt_ok.get("access-control-allow-origin"), VALID_EXT_ORIGIN)

        for bad_origin in ("https://evil.example", "http://127.0.0.1:9495", "chrome-extension://short", ""):
            hdrs = {"Origin": bad_origin} if bad_origin else {}
            st_opt, _, _ = _http_request(self.port, "OPTIONS", "/api/extension/import", headers=hdrs)
            self.assertEqual(st_opt, 403, f"OPTIONS should reject origin={bad_origin!r}")

        st_opt_host, _, _ = _http_request(
            self.port, "OPTIONS", "/api/extension/import",
            headers={"Origin": VALID_EXT_ORIGIN, "Host": f"evil.com:{self.port}"},
        )
        self.assertEqual(st_opt_host, 403)

        st_opt_proxy, _, _ = _http_request(
            self.port, "OPTIONS", "/api/extension/import",
            headers={"Origin": VALID_EXT_ORIGIN, "X-Forwarded-For": "1.2.3.4"},
        )
        self.assertEqual(st_opt_proxy, 403)

        # 4. Web origins rejected (403)
        for bad_origin in ("https://evil.example", "http://127.0.0.1:9495", "chrome-extension://notvalid"):
            st, _, _ = _http_request(
                self.port, "POST", "/api/extension/import",
                json.dumps({"file_path": str(valid_pdf)}).encode(),
                self._auth_headers(origin=bad_origin),
            )
            self.assertEqual(st, 403, f"POST should reject origin={bad_origin!r}")

        # 5. Spoofed Host rejected (403)
        hdrs_host = self._auth_headers()
        hdrs_host["Host"] = f"evil.com:{self.port}"
        st_host, _, _ = _http_request(
            self.port, "POST", "/api/extension/import",
            json.dumps({"file_path": str(valid_pdf)}).encode(), hdrs_host,
        )
        self.assertEqual(st_host, 403)

        # 6. Proxy headers rejected (403)
        for proxy_hdr in ("X-Forwarded-For", "Forwarded", "X-Real-IP"):
            hdrs_p = self._auth_headers()
            hdrs_p[proxy_hdr] = "10.0.0.1"
            st_p, _, _ = _http_request(
                self.port, "GET", "/api/extension/status", headers=hdrs_p,
            )
            self.assertEqual(st_p, 403, f"Should reject {proxy_hdr}")

        # 7. Missing / wrong token rejected (403)
        for tok in ("", "wrong-token-1234567890"):
            hdrs_t = {"Content-Type": "application/json", "Origin": VALID_EXT_ORIGIN}
            if tok:
                hdrs_t["X-BSS-Extension-Token"] = tok
            st_t, _, _ = _http_request(
                self.port, "POST", "/api/extension/import",
                json.dumps({"file_path": str(valid_pdf)}).encode(), hdrs_t,
            )
            self.assertEqual(st_t, 403)

        # 8. Path traversal, relative path, outside Downloads, ADS, and symlink escape
        bad_paths = [
            str(outside_pdf),
            str(self.downloads_dir / ".." / "outside" / "secret.pdf"),
            "safe_lecture.pdf",
            f"{valid_pdf}:hidden_stream",
        ]
        for bp in bad_paths:
            st_bp, _, _ = _http_request(
                self.port, "POST", "/api/extension/import",
                json.dumps({"file_path": bp, "course_code": "BADPATH"}).encode(),
                self._auth_headers(),
            )
            self.assertEqual(st_bp, 403, f"Should reject path={bp!r}")

        symlink_path = self.downloads_dir / "escape_link.pdf"
        symlink_created = False
        try:
            symlink_path.symlink_to(outside_pdf)
            symlink_created = True
        except (OSError, NotImplementedError):
            pass
        if symlink_created:
            st_sym_dl, _, _ = _http_request(
                self.port, "POST", "/api/extension/import",
                json.dumps({"file_path": str(symlink_path), "course_code": "SYMLINK"}).encode(),
                self._auth_headers(),
            )
            self.assertEqual(st_sym_dl, 403, "Symlink escaping Downloads must be rejected")

        # 9. Assessment & LTI blocking parity (403)
        blocked_urls = [
            "https://demo.brightspace.com/d2l/lms/quizzing/user/quiz_summary.d2l?qi=12",
            "https://demo.brightspace.com/d2l/lms/survey/user/attempt/survey_start_frame.d2l",
            "https://demo.brightspace.com/d2l/lms/dropbox/user/folder_submit_files.d2l",
            "https://demo.brightspace.com/d2l/le/content/100/view?type=exam",
            "https://www.gradescope.com/courses/12345/assignments/9",
            "https://app.crowdmark.com/student/assessments/abc",
            "https://school.mobius.cloud/modules/1",
            "https://webwork.school.edu/webwork2/course/hw1",
            "https://demo.brightspace.com/d2l/le/lti/99999",
        ]
        for url in blocked_urls:
            st_b, _, _ = _http_request(
                self.port, "POST", "/api/extension/import",
                json.dumps({
                    "file_path": str(valid_pdf),
                    "source_url": url,
                    "course_code": "BLOCKTEST",
                }).encode(),
                self._auth_headers(),
            )
            self.assertEqual(st_b, 403, f"Should block URL={url}")

        # Lecture media LTI is allowed
        st_lti_ok, _, d_lti_ok = _http_request(
            self.port, "POST", "/api/extension/import",
            json.dumps({
                "file_path": str(valid_pdf),
                "source_url": "https://mediaspace.school.edu/lti/launch",
                "topic_title": "Week 3 Kaltura Lecture Recording",
                "course_code": "MEDIAOK",
            }).encode(),
            self._auth_headers(),
        )
        self.assertEqual(st_lti_ok, 200, d_lti_ok.decode("utf-8"))

        # 10. Oversized JSON body (> 64 KB) -> 413, empty -> 400, bad JSON -> 400
        big_body = json.dumps({"file_path": str(valid_pdf), "pad": "x" * (70 * 1024)}).encode("utf-8")
        st_big, _, _ = _http_request(
            self.port, "POST", "/api/extension/import", big_body, self._auth_headers()
        )
        self.assertEqual(st_big, 413)

        st_empty, _, _ = _http_request(
            self.port, "POST", "/api/extension/import", b"", self._auth_headers()
        )
        self.assertEqual(st_empty, 400)

        st_mal, _, _ = _http_request(
            self.port, "POST", "/api/extension/import", b"{not-json", self._auth_headers()
        )
        self.assertEqual(st_mal, 400)

    def test_rejects_brightspace_html_wrapper_home_htm(self) -> None:
        home_htm = self.downloads_dir / "Home.htm"
        home_htm.write_text("<html><title>ITD7100 - Home</title></html>", encoding="utf-8")

        st, _, data = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            json.dumps({
                "file_path": str(home_htm),
                "source_url": "https://uottawa.brightspace.com/d2l/home/605654",
                "org_unit_id": "605654",
                "course_code": "ITD7100",
                "course_title": "ITD7100 Responsible Conduct Research",
            }).encode("utf-8"),
            self._auth_headers(),
        )
        self.assertEqual(st, 400, data.decode("utf-8"))
        self.assertFalse((self.courses_root / "ITD7100").exists())
        self.assertTrue(home_htm.is_file())

        # Genuine course HTML content file under /content/enforced/ still imports.
        notes_html = self.downloads_dir / "week1_notes.html"
        notes_html.write_text("<html><body><h1>Week 1 Notes</h1></body></html>", encoding="utf-8")
        st_ok, _, data_ok = _http_request(
            self.port,
            "POST",
            "/api/extension/import",
            json.dumps({
                "file_path": str(notes_html),
                "source_url": "https://uottawa.brightspace.com/content/enforced/605654-ITD7100/week1_notes.html",
                "org_unit_id": "605654",
                "course_code": "ITD7100",
                "course_title": "ITD7100 Responsible Conduct Research",
                "module_title": "Week 1",
                "topic_title": "Notes",
            }).encode("utf-8"),
            self._auth_headers(),
        )
        self.assertEqual(st_ok, 200, data_ok.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
