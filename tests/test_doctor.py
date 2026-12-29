"""Unit tests for scripts/doctor.py environment diagnostics."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import doctor  # noqa: E402


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class DoctorTests(unittest.TestCase):
    def test_run_doctor_against_repo_root(self) -> None:
        port = _free_port()
        report = doctor.run_doctor(repo_root=REPO_ROOT, host="127.0.0.1", port=port)
        names = [c["name"] for c in report["checks"]]
        self.assertEqual(
            names,
            [
                "python_version",
                "windowsapps_stub",
                "utf8_stdio",
                "mcp_json",
                "hooks_json",
                "study_panel_port",
            ],
        )
        by_name = {c["name"]: c for c in report["checks"]}
        self.assertEqual(by_name["python_version"]["status"], "ok")
        self.assertEqual(by_name["mcp_json"]["status"], "ok")
        self.assertEqual(by_name["hooks_json"]["status"], "ok")
        self.assertEqual(by_name["study_panel_port"]["status"], "ok")
        self.assertIn("bindable", by_name["study_panel_port"]["detail"])
        self.assertTrue(report["ok"])
        # Ensure JSON serializable
        json.dumps(report)

    def test_missing_or_invalid_configs_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "hooks").mkdir()
            (root / "hooks" / "hooks.json").write_text('{"wrong": {}}', encoding="utf-8")
            port = _free_port()
            report = doctor.run_doctor(repo_root=root, host="127.0.0.1", port=port)
            by_name = {c["name"]: c for c in report["checks"]}
            self.assertFalse(report["ok"])
            self.assertEqual(by_name["mcp_json"]["status"], "fail")
            self.assertEqual(by_name["hooks_json"]["status"], "fail")

    def test_windowsapps_stub_detection(self) -> None:
        with mock.patch.object(sys, "executable", r"C:\Users\u\AppData\Local\Microsoft\WindowsApps\python.exe"):
            res = doctor._check_windowsapps_stub()
            self.assertEqual(res["status"], "fail")
            self.assertIn("WindowsApps", res["detail"])

        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "python.exe"
            stub.write_bytes(b"")
            with (
                mock.patch.object(sys, "executable", r"C:\RealPython\python.exe"),
                mock.patch.object(doctor.shutil, "which", return_value=str(stub)),
            ):
                res2 = doctor._check_windowsapps_stub()
                self.assertEqual(res2["status"], "warn")
                self.assertIn("stub", res2["detail"].lower())

    def test_port_reachable_when_listening(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.bind(("127.0.0.1", 0))
            srv.listen(1)
            port = srv.getsockname()[1]
            res = doctor._check_study_panel_port("127.0.0.1", port)
            self.assertEqual(res["status"], "ok")
            self.assertIn("reachable", res["detail"])

    def test_cmd_doctor_json_and_text(self) -> None:
        port = _free_port()
        args_json = argparse.Namespace(json=True, host="127.0.0.1", port=port, repo_root=str(REPO_ROOT))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = doctor.cmd_doctor(args_json)
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["ok"])

        args_txt = argparse.Namespace(json=False, host="127.0.0.1", port=port, repo_root=str(REPO_ROOT))
        buf_txt = io.StringIO()
        with contextlib.redirect_stdout(buf_txt):
            rc_txt = doctor.cmd_doctor(args_txt)
        self.assertEqual(rc_txt, 0)
        self.assertIn("Summary:", buf_txt.getvalue())

    def test_zero_em_or_en_dashes(self) -> None:
        for p in (REPO_ROOT / "scripts" / "doctor.py", Path(__file__).resolve()):
            txt = p.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", txt, f"Em dash found in {p}")
            self.assertNotIn("\u2013", txt, f"En dash found in {p}")


if __name__ == "__main__":
    unittest.main()
