"""Unit and smoke tests for scripts/pipeline_sync.py and gemini_refine.py integration."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import gemini_refine  # noqa: E402
import pipeline_sync  # noqa: E402


class PipelineSyncTests(unittest.TestCase):
    def test_course_and_project_schema_and_gemini_preserve(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            course_dir = root / "CVG5175"
            course_dir.mkdir()
            (course_dir / "course_config.json").write_text(
                json.dumps({"course_code": "CVG5175", "sync": {}}), encoding="utf-8"
            )
            project_dir = root / "match-my-writing-style"
            project_dir.mkdir()

            c_bind = pipeline_sync.save_pipeline_binding(
                course_dir, doc_id="doc-c1", sheet_id="sheet-c1", project_type="course"
            )
            self.assertEqual(c_bind["workspace_kind"], "course")
            course_raw = json.loads((course_dir / "course_config.json").read_text(encoding="utf-8"))
            self.assertEqual(course_raw["sync"]["pipeline"]["dev_pipeline_doc_id"], "doc-c1")

            p_bind = pipeline_sync.save_pipeline_binding(
                project_dir, doc_id="doc-p1", sheet_id="sheet-p1", project_type="project"
            )
            self.assertEqual(p_bind["workspace_kind"], "project")
            gemini_refine.save_gemini_state(
                project_dir, {"status": "waiting", "status_message": "Testing"}
            )
            proj_raw = json.loads(
                (project_dir / ".brightspace-sync" / "gemini_state.json").read_text(encoding="utf-8")
            )
            self.assertEqual(proj_raw["pipeline"]["dev_pipeline_doc_id"], "doc-p1")
            self.assertEqual(proj_raw["status"], "waiting")

            pkt_cfg = gemini_refine.build_handoff_packet(
                "Refine this section", workspace_dir=project_dir
            )
            self.assertIn("Pipeline: Spec Rev unset | Doc doc-p1 | Sheet sheet-p1", pkt_cfg["packet"])

            unconfigured_dir = root / "plain-folder"
            unconfigured_dir.mkdir()
            pkt_plain = gemini_refine.build_handoff_packet(
                "Refine this section", workspace_dir=unconfigured_dir
            )
            self.assertNotIn("Pipeline:", pkt_plain["packet"])

    def test_legacy_cursor_fallback_and_non_destructive_migration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            unsat = root / "UNSAT2027"
            (unsat / ".sync_staging").mkdir(parents=True)
            legacy_txt = unsat / ".sync_staging" / "last_pipeline_rev.txt"
            legacy_txt.write_text("v1.9\n", encoding="utf-8")

            st_txt = pipeline_sync.load_pipeline_state(unsat)
            self.assertEqual(st_txt["spec_rev"], "v1.9")
            self.assertEqual(st_txt["cursor_source"], "legacy_txt")

            style = root / "match-my-writing-style"
            (style / ".sync_staging").mkdir(parents=True)
            legacy_json = style / ".sync_staging" / "last_style_pipeline_rev.json"
            legacy_json.write_text(
                json.dumps({"spec_rev": "v2.1", "modules": {"MOD-01": "1.0"}}),
                encoding="utf-8",
            )
            pipeline_sync.save_pipeline_binding(style, doc_id="doc-style", project_type="project")
            st_json = pipeline_sync.load_pipeline_state(style)
            self.assertEqual(st_json["spec_rev"], "v2.1")
            self.assertEqual(st_json["modules"], {"MOD-01": "1.0"})
            self.assertEqual(st_json["cursor_source"], "legacy_json")

            res = pipeline_sync.pull_pipeline(
                style,
                export_fn=lambda _doc: "Spec Rev: v2.2\nMOD-01: 1.1\n",
                sleep_fn=lambda _d: None,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["state"]["spec_rev"], "v2.2")
            self.assertTrue((style / ".sync_staging" / "pipeline_state.json").is_file())
            self.assertTrue(legacy_json.is_file())

    def test_exponential_backoff_and_offline_fallback_on_403_and_ssl(self) -> None:
        for err_msg in (
            "HTTP 403 rateLimitExceeded",
            "HTTP 429 Too Many Requests",
            "schannel: SEC_E_UNTRUSTED_ROOT",
        ):
            with tempfile.TemporaryDirectory() as tmp:
                wdir = Path(tmp)
                pipeline_sync.save_pipeline_binding(wdir, doc_id="doc-403", sheet_id="sheet-1")
                pipeline_sync.save_pipeline_state(
                    wdir, {"spec_rev": "v3.0", "modules": {}, "last_synced_utc": None, "last_error": None}
                )
                delays: list[float] = []

                def _fail(_doc: str, msg: str = err_msg) -> str:
                    raise RuntimeError(msg)

                res = pipeline_sync.pull_pipeline(
                    wdir,
                    max_retries=3,
                    base_delay=0.5,
                    write_payload_on_error=True,
                    export_fn=_fail,
                    sleep_fn=delays.append,
                )
                self.assertFalse(res["ok"])
                self.assertTrue(res["offline_fallback"])
                self.assertEqual(res["attempts"], 4)
                self.assertEqual(delays, [0.5, 1.0, 2.0])
                self.assertEqual(res["state"]["spec_rev"], "v3.0")
                self.assertIn(err_msg.split()[0], res["state"]["last_error"])
                self.assertTrue(Path(res["payload_path"]).is_file())

                unconfigured = wdir / "no-doc"
                unconfigured.mkdir()
                rc = pipeline_sync.main(
                    [
                        "pull",
                        "--workspace",
                        str(unconfigured),
                        "--active-workspace",
                        str(wdir),
                    ]
                )
                self.assertEqual(rc, 0)

    def test_part_a_part_b_truncation_and_deterministic_payload(self) -> None:
        doc_body = (
            "Spec Rev: v4.0\n"
            "MOD-01: 2.0\n"
            "Part A summary line\n"
            "## PART B\n"
            "MOD-99: 9.9\n"
        )
        parsed_trunc = pipeline_sync.parse_pipeline_doc_delta(doc_body, previous_rev="v3.9")
        self.assertTrue(parsed_trunc["part_b_truncated"])
        self.assertIn("MOD-01", parsed_trunc["modules"])
        self.assertNotIn("MOD-99", parsed_trunc["modules"])

        doc_with_inv = (
            "Spec Rev: v4.1\n"
            "Part B invariant modified in this revision.\n"
            "## PART B\n"
            "MOD-99: 9.9\n"
        )
        parsed_full = pipeline_sync.parse_pipeline_doc_delta(doc_with_inv, previous_rev="v4.0")
        self.assertFalse(parsed_full["part_b_truncated"])
        self.assertTrue(parsed_full["part_b_invariant_changed"])
        self.assertEqual(parsed_full["modules"]["MOD-99"], "9.9")

        with tempfile.TemporaryDirectory() as tmp:
            wdir = Path(tmp)
            pipeline_sync.save_pipeline_binding(wdir, doc_id="doc-x", sheet_id="sheet-x")
            p1 = pipeline_sync.write_drive_sync_payload(
                wdir,
                summary="Shipped \u2014 clean sync \u2013 v1",
                commit="abc1234",
                status_note="Verified",
                spec_rev="v4.1",
            )
            txt1 = p1.read_text(encoding="utf-8")
            p2 = pipeline_sync.write_drive_sync_payload(
                wdir,
                summary="Shipped \u2014 clean sync \u2013 v1",
                commit="abc1234",
                status_note="Verified",
                spec_rev="v4.1",
            )
            self.assertEqual(txt1, p2.read_text(encoding="utf-8"))
            self.assertNotIn("\u2014", txt1)
            self.assertNotIn("\u2013", txt1)

    def test_cross_workspace_boundary_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            active = root / "active-ws"
            other = root / "other-ws"
            active.mkdir()
            other.mkdir()

            rc_blocked = pipeline_sync.main(
                [
                    "init",
                    "--workspace",
                    str(other),
                    "--active-workspace",
                    str(active),
                    "--doc-id",
                    "doc-out",
                ]
            )
            self.assertEqual(rc_blocked, 2)
            self.assertFalse((other / ".brightspace-sync" / "gemini_state.json").exists())

            rc_allowed = pipeline_sync.main(
                [
                    "init",
                    "--workspace",
                    str(other),
                    "--active-workspace",
                    str(active),
                    "--allow-outside-workspace",
                    "--doc-id",
                    "doc-out",
                ]
            )
            self.assertEqual(rc_allowed, 0)
            self.assertTrue((other / ".gitignore").is_file())

    def test_default_gdrive_export_temp_file_and_stdout_fallback(self) -> None:
        def _fake_file_run(cmd: list[str], **_kwargs: object) -> mock.Mock:
            self.assertEqual(Path(cmd[0]).stem.lower(), "gdrive")
            self.assertEqual(cmd[1:4], ["readonly", "export", "doc-live-1"])
            self.assertEqual(cmd[5:], ["--format", "txt"])
            Path(cmd[4]).write_text("Spec Rev: 2026-12-14.01\nPart A\n", encoding="utf-8")
            return mock.Mock(returncode=0, stdout="", stderr="")

        with mock.patch.object(pipeline_sync.subprocess, "run", side_effect=_fake_file_run):
            text = pipeline_sync._default_gdrive_export("doc-live-1")
        self.assertIn("Spec Rev: 2026-12-14.01", text)

        def _fake_stdout_run(cmd: list[str], **_kwargs: object) -> mock.Mock:
            return mock.Mock(returncode=0, stdout="Spec Rev: stdout-1\n", stderr="")

        with mock.patch.object(pipeline_sync.subprocess, "run", side_effect=_fake_stdout_run):
            text_out = pipeline_sync._default_gdrive_export("doc-live-2")
        self.assertEqual(text_out, "Spec Rev: stdout-1\n")

    def test_iterate_handoff_and_boundary_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            active = root / "active"
            outside = root / "outside"
            active.mkdir()
            outside.mkdir()

            rc_blocked = pipeline_sync.main(
                [
                    "iterate",
                    "--workspace",
                    str(outside),
                    "--active-workspace",
                    str(active),
                    "--comments",
                    "Should fail",
                ]
            )
            self.assertEqual(rc_blocked, 2)
            self.assertFalse((outside / ".sync_staging" / "handoff.md").exists())

            pipeline_sync.save_pipeline_binding(active, doc_id="doc-iter", sheet_id="sheet-iter")
            pipeline_sync.save_pipeline_state(
                active, {"spec_rev": "v5.0", "modules": {}, "last_synced_utc": None, "last_error": None}
            )
            res = pipeline_sync.write_iteration_handoff(
                active,
                comments="Refine \u2014 Part A summary",
                checks_output="10 tests passed",
                triggers="`/plan`, \"/ponytail-review\"",
                include_git_diff=False,
            )
            self.assertTrue(res["ok"])
            self.assertFalse(res["git_diff_included"])
            handoff_txt = Path(res["handoff_path"]).read_text(encoding="utf-8")
            self.assertIn("Spec Rev: v5.0", handoff_txt)
            self.assertIn("Requested Bare Triggers: /plan /ponytail-review", handoff_txt)
            self.assertIn("10 tests passed", handoff_txt)
            self.assertNotIn("\u2014", handoff_txt)
            self.assertTrue(Path(res["payload_path"]).is_file())
            ledger_txt = Path(res["ledger_path"]).read_text(encoding="utf-8")
            self.assertIn("handoff | rev=v5.0", ledger_txt)

    def test_read_iteration_response_sanitizes_and_handles_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wdir = Path(tmp)
            missing = pipeline_sync.read_iteration_response(wdir)
            self.assertFalse(missing["ok"])
            self.assertTrue(missing["approval_required"])

            resp_path = wdir / ".sync_staging" / "response.md"
            resp_path.parent.mkdir(parents=True, exist_ok=True)
            resp_path.write_text(
                "```markdown\nUse `/plan` and \"/ponytail-review\" with `@match-my-writing-style` \u2014 cleanly.\n```\n",
                encoding="utf-8",
            )
            res = pipeline_sync.read_iteration_response(wdir)
            self.assertTrue(res["ok"])
            self.assertTrue(res["approval_required"])
            self.assertEqual(
                res["response_text"],
                "Use /plan and /ponytail-review with @match-my-writing-style ,  cleanly.",
            )
            self.assertNotIn("\u2014", res["response_text"])
            ledger_txt = (wdir / ".sync_staging" / "session_ledger.md").read_text(encoding="utf-8")
            self.assertIn("response | rev=untracked | source=response.md", ledger_txt)

            outside_file = wdir.parent / "outside_resp.md"
            outside_file.write_text("Use `/plan`", encoding="utf-8")
            rc_blocked = pipeline_sync.main(
                [
                    "read-response",
                    "--workspace",
                    str(wdir),
                    "--response-file",
                    str(outside_file),
                ]
            )
            self.assertEqual(rc_blocked, 2)
            rc_allowed = pipeline_sync.main(
                [
                    "read-response",
                    "--workspace",
                    str(wdir),
                    "--response-file",
                    str(outside_file),
                    "--allow-outside-workspace",
                ]
            )
            self.assertEqual(rc_allowed, 0)

    def test_course_workspace_falls_back_to_sync_staging_pipeline_binding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wdir = Path(tmp) / "UNSAT2027"
            wdir.mkdir()
            (wdir / "course_config.json").write_text(
                json.dumps({"course_code": "UNSAT2027", "sync": {"notebooklm": {"enabled": True}}}),
                encoding="utf-8",
            )
            staging = wdir / ".sync_staging"
            staging.mkdir()
            (staging / "pipeline_binding.json").write_text(
                json.dumps(
                    {
                        "sync_mode": "standard",
                        "dev_pipeline_doc_id": "doc-unsat-1",
                        "build_tracker_sheet_id": "sheet-unsat-1",
                    }
                ),
                encoding="utf-8",
            )
            binding = pipeline_sync.load_pipeline_binding(wdir)
            self.assertEqual(binding["workspace_kind"], "course")
            self.assertEqual(binding["dev_pipeline_doc_id"], "doc-unsat-1")
            self.assertEqual(binding["build_tracker_sheet_id"], "sheet-unsat-1")


if __name__ == "__main__":
    unittest.main()
