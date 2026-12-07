"""Unit tests for scripts/research_pipeline.py (mocked network, zero live HTTP)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import research_pipeline  # noqa: E402


class ResearchPipelineTests(unittest.TestCase):
    def test_extract_and_offline_retrieve_plan(self) -> None:
        sample = (
            '1. Smith et al. (2024). "Expansive Clay Swell Modeling". doi: 10.1000/test.doi.1\n'
            '2. Doe (2025). "Mesh Convergence Study". arXiv:2501.01234\n'
        )
        refs = research_pipeline.extract_candidate_references(sample)
        self.assertEqual(len(refs), 2)
        self.assertEqual(refs[0]["doi"], "10.1000/test.doi.1")
        self.assertEqual(refs[1]["arxiv_id"], "2501.01234")

        with tempfile.TemporaryDirectory() as tmp:
            cdir = Path(tmp)
            plan = research_pipeline.build_retrieve_plan(cdir, sample, offline=True)
            self.assertEqual(plan["reference_count"], 2)
            self.assertEqual(plan["oa_resolved_count"], 1)  # arXiv link built cleanly
            self.assertEqual(plan["paywalled_or_manual_count"], 1)  # DOI halted cleanly offline
            self.assertIn("scopus_boolean", plan["entries"][0]["retrieval"]["institutional_guidance"])
            self.assertIn(
                "NEVER use Sci-Hub",
                plan["entries"][0]["retrieval"]["institutional_guidance"]["shadow_library_policy"],
            )

    def test_crossref_openalex_and_unpaywall_mocked_cascade(self) -> None:
        ref = {"doi": "10.1000/clay.2025", "arxiv_id": "", "title_guess": "Expansive Clay Modeling", "raw": ""}

        def fake_get(url: str, timeout: int = 12):
            if "api.crossref.org" in url:
                return {
                    "message": {
                        "DOI": "10.1000/clay.2025",
                        "title": ["Expansive Clay Modeling"],
                        "issued": {"date-parts": [[2025]]},
                        "container-title": ["Canadian Geotechnical Journal"],
                    }
                }
            if "api.unpaywall.org" in url:
                return {"best_oa_location": {"url_for_pdf": "https://example.org/clay2025.pdf"}}
            return {}

        with mock.patch("research_pipeline._http_get_json", side_effect=fake_get):
            ver = research_pipeline.verify_reference_crossref_openalex(ref)
            self.assertEqual(ver["status"], "ok")
            cas = research_pipeline.cascade_open_access_retrieval(ref, verified=ver, email="student@example.edu")
            self.assertTrue(cas["resolved"])
            self.assertEqual(cas["provider"], "unpaywall")
            self.assertEqual(cas["pdf_url"], "https://example.org/clay2025.pdf")

    def test_selective_deep_research_dry_run_and_quarantined_exec(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cdir = Path(tmp)
            (cdir / "manifest.json").write_text(json.dumps({"items": {}}), encoding="utf-8")

            t0 = research_pipeline.run_deep_research(cdir, "expansive clay", tier="tier_0_skip")
            self.assertFalse(t0["executed_paid_api"])

            t1 = research_pipeline.run_deep_research(cdir, "expansive clay", tier="tier_1_consumer")
            self.assertIn("consumer_prompt", t1)
            self.assertFalse(t1["executed_paid_api"])

            dry = research_pipeline.run_deep_research(cdir, "expansive clay", tier="tier_2_api", confirm_paid_api=False)
            self.assertTrue(dry["dry_run"])
            self.assertFalse(dry["executed_paid_api"])
            self.assertEqual(dry["model"], "deep-research-preview-04-2026")

            fake_resp = {
                "id": "inter-123",
                "status": "completed",
                "steps": [{"title": "Search Scopus"}, {"title": "Synthesize terms"}],
                "outputs": [{"text": "Candidate terms and DOIs"}],
            }
            with mock.patch("research_pipeline._http_post_json", return_value=fake_resp):
                executed = research_pipeline.run_deep_research(
                    cdir,
                    "expansive clay",
                    tier="tier_2_api",
                    confirm_paid_api=True,
                    api_key="in-memory-key-only",
                )
            self.assertTrue(executed["executed_paid_api"])
            self.assertTrue(executed["is_discovery_quarantined"])
            self.assertFalse(executed["active_for_query"])
            self.assertTrue((cdir / executed["local_path"]).is_file())
            manifest = json.loads((cdir / "manifest.json").read_text(encoding="utf-8"))
            entry = next(iter(manifest["items"].values()))
            self.assertTrue(entry["is_discovery_quarantined"])
            self.assertFalse(entry["active_for_query"])


if __name__ == "__main__":
    unittest.main()
