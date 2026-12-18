"""Unit tests for scripts/paper_fetch.py (mocked network, zero live HTTP)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import paper_fetch  # noqa: E402


class PaperFetchTests(unittest.TestCase):
    def test_scaffold_workspace_and_folder_tier_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folders = paper_fetch.scaffold_workspace(root)
            for name in (
                "01-Base-Papers",
                "02-Secondary-Sources",
                "03-Discovery-Reports",
                "drafts",
            ):
                self.assertIn(name, folders)
                self.assertTrue(folders[name].is_dir())

        self.assertEqual(paper_fetch.map_folder_tier("01-Base-Papers"), "01-Base-Papers")
        self.assertEqual(paper_fetch.map_folder_tier("base"), "01-Base-Papers")
        self.assertEqual(paper_fetch.map_folder_tier("primary"), "01-Base-Papers")
        self.assertEqual(
            paper_fetch.map_folder_tier("02-Secondary-Sources/"),
            "02-Secondary-Sources",
        )
        self.assertEqual(
            paper_fetch.map_folder_tier("secondary"),
            "02-Secondary-Sources",
        )
        self.assertEqual(paper_fetch.map_folder_tier(None), "02-Secondary-Sources")

    def test_check_extensions_not_configured_and_gitignore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gi = root / ".gitignore"
            gi.write_text(".brightspace-sync/\n.sync_staging/\n", encoding="utf-8")
            ext = root / ".brightspace-sync" / "extensions.json"

            status = paper_fetch.check_extensions(ext, gi)
            self.assertFalse(status["configured"])
            self.assertTrue(status["valid"])
            self.assertTrue(status["gitignore_covered"])
            self.assertEqual(
                status["status_line"],
                "Local Retrieval Extensions: Not Configured (using Open Access / DOI + Omni / ILL fallback)",
            )

            # Missing .gitignore is flagged
            status_no_gi = paper_fetch.check_extensions(ext, root / "missing.gitignore")
            self.assertFalse(status_no_gi["gitignore_covered"])

    def test_check_extensions_configured_and_invalid_schemas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gi = root / ".gitignore"
            gi.write_text(".brightspace-sync/\n", encoding="utf-8")
            ext_dir = root / ".brightspace-sync"
            ext_dir.mkdir(parents=True, exist_ok=True)
            ext = ext_dir / "extensions.json"

            valid_payload = {
                "providers": [
                    {
                        "name": "unpaywall_polite",
                        "type": "unpaywall",
                        "enabled": True,
                        "url_template": "https://api.unpaywall.org/v2/{doi}?email={email}",
                    },
                    {
                        "name": "uottawa_omni",
                        "type": "institutional_library",
                        "enabled": True,
                        "url_template": "https://library.example.edu/resolve?doi={doi}",
                    },
                    {
                        "name": "disabled_hook",
                        "type": "local_provider",
                        "enabled": False,
                        "path": "/local/cache",
                    },
                ]
            }
            ext.write_text(json.dumps(valid_payload), encoding="utf-8")
            status = paper_fetch.check_extensions(ext, gi)
            self.assertTrue(status["configured"])
            self.assertTrue(status["valid"])
            self.assertTrue(status["gitignore_covered"])
            self.assertEqual(
                status["status_line"],
                "Local Retrieval Extensions: Configured (unpaywall_polite, uottawa_omni)",
            )

            # Invalid provider type
            bad_schema = {
                "providers": [
                    {"name": "bad_one", "type": "unknown_mirror", "enabled": True}
                ]
            }
            ext.write_text(json.dumps(bad_schema), encoding="utf-8")
            bad_status = paper_fetch.check_extensions(ext, gi)
            self.assertFalse(bad_status["valid"])
            self.assertTrue(bad_status["errors"])

            # Invalid JSON
            ext.write_text("{not-valid-json", encoding="utf-8")
            corrupt_status = paper_fetch.check_extensions(ext, gi)
            self.assertFalse(corrupt_status["valid"])

            # CLI returns exit code 1 on invalid schema
            rc = paper_fetch.main(
                [
                    "--check-extensions",
                    "--extensions-path",
                    str(ext),
                    "--gitignore-path",
                    str(gi),
                ]
            )
            self.assertEqual(rc, 1)

    def test_gate2_validate_downloaded_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            valid_pdf = root / "valid.pdf"
            valid_pdf.write_bytes(b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n")
            ok, _ = paper_fetch.validate_downloaded_file(valid_pdf)
            self.assertTrue(ok)

            empty_pdf = root / "empty.pdf"
            empty_pdf.write_bytes(b"")
            ok, reason = paper_fetch.validate_downloaded_file(empty_pdf)
            self.assertFalse(ok)
            self.assertIn("0 bytes", reason)

            html_pdf = root / "error.pdf"
            html_pdf.write_bytes(b"<!DOCTYPE html><html><title>403</title></html>")
            ok, reason = paper_fetch.validate_downloaded_file(html_pdf)
            self.assertFalse(ok)
            self.assertIn("HTML", reason)

            txt_pdf = root / "notpdf.pdf"
            txt_pdf.write_bytes(b"Just plain text payload")
            ok, reason = paper_fetch.validate_downloaded_file(txt_pdf)
            self.assertFalse(ok)
            self.assertIn("%PDF-", reason)

            ok, _ = paper_fetch.validate_downloaded_file(root / "missing.pdf")
            self.assertFalse(ok)

    def test_deterministic_filename_and_sanitization(self) -> None:
        p1 = {
            "authors": ["Joan Berghuijs", "Jane Doe"],
            "year": 2025,
            "title": "Expansive Clay: Swell/Shrink? <Modeling> in Unsaturated Soils*",
        }
        self.assertEqual(
            paper_fetch.build_paper_filename(p1),
            "Berghuijs_2025_ExpansiveClaySwellShrink.pdf",
        )

        p2 = {
            "authors": "Müller, Hans and Smith, A.",
            "year": "2024",
            "title": "A Study of Hydraulic Conductivity",
        }
        self.assertEqual(
            paper_fetch.build_paper_filename(p2),
            "Muller_2024_StudyHydraulicConductivity.pdf",
        )

        p3 = {"authors": None, "year": None, "title": ""}
        self.assertEqual(
            paper_fetch.build_paper_filename(p3),
            "Unknown_nd_Untitled.pdf",
        )

    def test_fetch_papers_mocked_download_gate2_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            staging = root / ".sync_staging" / "gemini_handoff"
            staging.mkdir(parents=True, exist_ok=True)
            screened_path = staging / "screened_papers.json"
            screened_path.write_text(
                json.dumps(
                    {
                        "papers": [
                            {
                                "title": "Expansive Clay Swell Modeling",
                                "authors": ["Smith, A.", "Doe, B."],
                                "year": 2024,
                                "doi": "10.1000/clay.2024",
                                "folder_tier": "01-Base-Papers",
                            },
                            {
                                "title": "Mesh Convergence in Finite Elements",
                                "authors": ["Jane Doe"],
                                "year": 2025,
                                "doi": "",
                                "arxiv_id": "2501.01234",
                                "folder_tier": "02-Secondary-Sources",
                            },
                            {
                                "title": "Paywalled Geotechnical Monograph",
                                "authors": ["Brown, C."],
                                "year": 2023,
                                "doi": "10.1000/paywalled.2023",
                                "folder_tier": "secondary",
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )

            def fake_get_json(url: str, timeout: int = 12, email: str | None = None):
                if "10.1000/clay.2024" in url and "api.openalex.org" in url:
                    return {
                        "best_oa_location": {
                            "pdf_url": "https://example.org/clay2024.pdf"
                        }
                    }
                if "10.1000/paywalled.2023" in url and "api.openalex.org" in url:
                    return {
                        "best_oa_location": {
                            "pdf_url": "https://example.org/paywall_gate.pdf"
                        }
                    }
                return {}

            def fake_download_bytes(url: str, timeout: int = 20, email: str | None = None):
                if "clay2024.pdf" in url or "2501.01234.pdf" in url:
                    return b"%PDF-1.7\n%valid-content\n"
                if "paywall_gate.pdf" in url:
                    return b"<!DOCTYPE html><html><body>Login required</body></html>"
                return b""

            with mock.patch("paper_fetch._http_get_json", side_effect=fake_get_json), mock.patch(
                "paper_fetch._http_download_bytes", side_effect=fake_download_bytes
            ):
                summary = paper_fetch.fetch_papers(
                    screened_path,
                    root,
                    offline=False,
                    email="student@example.edu",
                )

            self.assertEqual(summary["total_papers"], 3)
            self.assertEqual(summary["downloaded_count"], 2)
            self.assertEqual(summary["unresolved_count"], 1)

            base_pdf = root / "01-Base-Papers" / "Smith_2024_ExpansiveClaySwellModeling.pdf"
            sec_pdf = root / "02-Secondary-Sources" / "Doe_2025_MeshConvergenceFiniteElements.pdf"
            paywall_pdf = root / "02-Secondary-Sources" / "Brown_2023_PaywalledGeotechnicalMonograph.pdf"
            self.assertTrue(base_pdf.is_file())
            self.assertTrue(sec_pdf.is_file())
            self.assertFalse(paywall_pdf.exists())
            self.assertFalse(paywall_pdf.with_suffix(".pdf.part").exists())

            fallback_file = Path(summary["fallback_path"])
            self.assertTrue(fallback_file.is_file())
            fb_text = fallback_file.read_text(encoding="utf-8")
            self.assertIn("10.1000/paywalled.2023", fb_text)
            self.assertIn("Omni Search Query", fb_text)
            self.assertIn("Interlibrary Loan", fb_text)
            self.assertIn("Author Email Draft", fb_text)

    def test_cli_offline_and_check_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            screened_path = root / "screened_papers.json"
            screened_path.write_text(
                json.dumps(
                    [
                        {
                            "title": "Offline Paper",
                            "authors": ["Lee, K."],
                            "year": 2022,
                            "doi": "10.1000/offline.2022",
                            "folder_tier": "01-Base-Papers",
                        }
                    ]
                ),
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = paper_fetch.main(
                    [
                        "--check-extensions",
                        "--extensions-path",
                        str(root / ".brightspace-sync" / "extensions.json"),
                        "--gitignore-path",
                        str(root / ".gitignore"),
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertIn(
                "Local Retrieval Extensions: Not Configured (using Open Access / DOI + Omni / ILL fallback)",
                buf.getvalue(),
            )

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = paper_fetch.main(
                    [
                        "--input",
                        str(screened_path),
                        "--output-dir",
                        str(root),
                        "--offline",
                        "--json",
                    ]
                )
            self.assertEqual(rc2, 0)
            parsed = json.loads(buf2.getvalue())
            self.assertEqual(parsed["total_papers"], 1)
            self.assertEqual(parsed["unresolved_count"], 1)
            self.assertTrue((root / "01-Base-Papers").is_dir())
            self.assertTrue((root / "03-Discovery-Reports" / "unresolved_papers.md").is_file())

    def test_sci_source_chain_placeholders_and_fallback_order(self) -> None:
        self.assertEqual(
            [src["name"] for src in paper_fetch.SCI_SOURCE_CHAIN],
            [
                "Sci-Primary",
                "Sci-Fallback-1",
                "Sci-Fallback-2",
                "Sci-Fallback-3",
                "Sci-Fallback-4",
            ],
        )
        for src in paper_fetch.SCI_SOURCE_CHAIN:
            self.assertFalse(paper_fetch.is_placeholder_url(src["url_template"]))

        paper = {"title": "Test Paper", "doi": "10.1000/test.2026"}
        # Placeholder URLs are skipped by default in live resolution
        default_cands = paper_fetch.resolve_pdf_candidates(paper, offline=True)
        self.assertEqual(len(default_cands), 5)

        # Including placeholders exposes all 5 Sci slots in order
        all_cands = paper_fetch.resolve_pdf_candidates(
            paper, offline=True, include_placeholders=True
        )
        self.assertEqual(
            [c["provider"] for c in all_cands],
            [
                "Sci-Primary",
                "Sci-Fallback-1",
                "Sci-Fallback-2",
                "Sci-Fallback-3",
                "Sci-Fallback-4",
            ],
        )

        # Custom non-placeholder chain activates automatically in order
        custom_chain = (
            {"name": "Sci-Primary", "url_template": "https://primary.test.invalid/{doi}"},
            {"name": "Sci-Fallback-1", "url_template": "https://fb1.test.invalid/{doi}"},
            {"name": "Sci-Fallback-2", "url_template": "https://fb2.test.invalid/{doi}"},
            {"name": "Sci-Fallback-3", "url_template": "https://fb3.test.invalid/{doi}"},
            {"name": "Sci-Fallback-4", "url_template": "https://fb4.test.invalid/{doi}"},
        )
        custom_cands = paper_fetch.resolve_pdf_candidates(
            paper, offline=True, sci_sources=custom_chain
        )
        self.assertEqual(len(custom_cands), 5)
        self.assertEqual(custom_cands[0]["provider"], "Sci-Primary")
        self.assertEqual(custom_cands[4]["provider"], "Sci-Fallback-4")

    def test_extensions_fallback_urls_schema_and_resolution(self) -> None:
        valid_payload = {
            "providers": [
                {
                    "name": "Sci-Primary",
                    "type": "local_provider",
                    "enabled": True,
                    "url_template": "https://primary.test.invalid/{doi}",
                    "fallback_urls": [
                        "https://fb1.test.invalid/{doi}",
                        "https://fb2.test.invalid/{doi}",
                        "https://fb3.test.invalid/{doi}",
                        "https://fb4.test.invalid/{doi}",
                    ],
                }
            ]
        }
        is_valid, errors, providers = paper_fetch.validate_extensions_schema(valid_payload)
        self.assertTrue(is_valid, errors)
        self.assertEqual(len(providers), 1)

        cands = paper_fetch.resolve_pdf_candidates(
            {"title": "Fallback Test", "doi": "10.1000/fb.2026"},
            offline=True,
            extensions=providers,
        )
        self.assertEqual(
            [c["provider"] for c in cands],
            [
                "Sci-Primary",
                "Sci-Primary_fallback_1",
                "Sci-Primary_fallback_2",
                "Sci-Primary_fallback_3",
                "Sci-Primary_fallback_4",
                "Sci-Primary",
                "Sci-Fallback-1",
                "Sci-Fallback-2",
                "Sci-Fallback-3",
                "Sci-Fallback-4",
            ],
        )

        # Invalid fallback_urls (not a list or invalid scheme)
        bad_non_list = {
            "providers": [
                {
                    "name": "Sci-Primary",
                    "type": "local_provider",
                    "enabled": True,
                    "fallback_urls": "https://fb1.test.invalid/{doi}",
                }
            ]
        }
        ok1, errs1, _ = paper_fetch.validate_extensions_schema(bad_non_list)
        self.assertFalse(ok1)
        self.assertTrue(errs1)

        bad_scheme = {
            "providers": [
                {
                    "name": "Sci-Primary",
                    "type": "local_provider",
                    "enabled": True,
                    "fallback_urls": ["ftp://invalid.test/{doi}"],
                }
            ]
        }
        ok2, errs2, _ = paper_fetch.validate_extensions_schema(bad_scheme)
        self.assertFalse(ok2)
        self.assertTrue(errs2)

    def test_polite_pool_email_priority_and_unpaywall_activation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(
                json.dumps({"email": "profile@example.org"}),
                encoding="utf-8",
            )
            missing_cfg = Path(tmp) / "missing.json"

            with mock.patch.dict(
                "os.environ",
                {
                    "UNPAYWALL_EMAIL": "unpaywall@example.org",
                    "OPENALEX_EMAIL": "openalex@example.org",
                },
                clear=True,
            ), mock.patch(
                "paper_fetch._read_git_user_email",
                return_value="gituser@example.org",
            ):
                # 1. Explicit CLI flag wins over everything
                self.assertEqual(
                    paper_fetch.resolve_polite_pool_email(
                        "cli@example.org", config_paths=[cfg_path]
                    ),
                    "cli@example.org",
                )
                # 2. UNPAYWALL_EMAIL wins over OPENALEX_EMAIL, config, git, and default
                self.assertEqual(
                    paper_fetch.resolve_polite_pool_email(
                        None, config_paths=[cfg_path]
                    ),
                    "unpaywall@example.org",
                )

            with mock.patch.dict(
                "os.environ",
                {"OPENALEX_EMAIL": "openalex@example.org"},
                clear=True,
            ), mock.patch(
                "paper_fetch._read_git_user_email",
                return_value="gituser@example.org",
            ):
                self.assertEqual(
                    paper_fetch.resolve_polite_pool_email(
                        None, config_paths=[cfg_path]
                    ),
                    "openalex@example.org",
                )

            with mock.patch.dict("os.environ", {}, clear=True), mock.patch(
                "paper_fetch._read_git_user_email",
                return_value="gituser@example.org",
            ):
                # 3a. Local plugin/profile config wins over git
                self.assertEqual(
                    paper_fetch.resolve_polite_pool_email(
                        None, config_paths=[cfg_path]
                    ),
                    "profile@example.org",
                )
                # 3b. Git config wins over shared fallback
                self.assertEqual(
                    paper_fetch.resolve_polite_pool_email(
                        None, config_paths=[missing_cfg]
                    ),
                    "gituser@example.org",
                )

            with mock.patch.dict("os.environ", {}, clear=True), mock.patch(
                "paper_fetch._read_git_user_email",
                return_value=None,
            ):
                # 4. Shared fallback email when nothing else is configured
                self.assertEqual(
                    paper_fetch.resolve_polite_pool_email(
                        None, config_paths=[missing_cfg]
                    ),
                    paper_fetch.DEFAULT_POLITE_POOL_EMAIL,
                )

        # Verify Unpaywall is automatically activated when email=None
        seen_urls: list[str] = []

        def fake_get_json(url: str, timeout: int = 12, email: str | None = None):
            seen_urls.append(url)
            if "api.unpaywall.org" in url:
                return {
                    "best_oa_location": {
                        "url_for_pdf": "https://repo.example.org/paper.pdf"
                    }
                }
            return {}

        with mock.patch.dict("os.environ", {}, clear=True), mock.patch(
            "paper_fetch._read_git_user_email",
            return_value=None,
        ), mock.patch(
            "paper_fetch.Path.home",
            return_value=Path("/nonexistent-home-dir"),
        ), mock.patch(
            "paper_fetch._http_get_json",
            side_effect=fake_get_json,
        ):
            cands = paper_fetch.resolve_pdf_candidates(
                {"title": "Auto Unpaywall", "doi": "10.1000/auto.2026"},
                email=None,
                sci_sources=(),
            )
        self.assertTrue(any("api.unpaywall.org" in u for u in seen_urls))
        self.assertTrue(any(c["provider"] == "unpaywall" for c in cands))


if __name__ == "__main__":
    unittest.main()
