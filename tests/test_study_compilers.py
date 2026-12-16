"""Unit tests for scripts/compile_study_guide.py and optional pdf_slide_indexer integration."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import compile_study_guide as csg  # noqa: E402


class OmmlAndTableCompilationTests(unittest.TestCase):
    def test_latex_to_omml_well_formed_and_elements(self) -> None:
        inline_xml = csg.latex_to_omml(r"\frac{\sigma_{1} + \theta^2}{\sqrt{\Delta x}}", display=False)
        root = ET.fromstring(inline_xml)
        self.assertTrue(root.tag.endswith("}oMath"))
        self.assertIn("m:f", inline_xml)
        self.assertIn("m:rad", inline_xml)
        self.assertIn("m:sSub", inline_xml)
        self.assertIn("m:sSup", inline_xml)
        self.assertIn("\u03c3", inline_xml)
        self.assertIn("\u03b8", inline_xml)
        self.assertIn("\u0394", inline_xml)

        display_xml = csg.latex_to_omml(r"c_{u}^{max} = \sqrt[3]{\alpha}", display=True)
        d_root = ET.fromstring(display_xml)
        self.assertTrue(d_root.tag.endswith("}oMathPara"))
        self.assertIn("m:sSubSup", display_xml)
        self.assertIn("\u03b1", display_xml)

    def test_csv_and_broken_latex_sanitization(self) -> None:
        md = (
            "# Geotechnical Summary\n\n"
            "## Shear Strength\n"
            "Effective stress is $\\sigma' = \\frac{\\tau}{\\tan(\\phi$ and $\\alpha_{1}$.\n\n"
            "```csv\n"
            "Soil,Phi_deg,c_kPa\n"
            "Sand,34,0\n"
            "Clay,22,15\n"
            "```\n\n"
            "Layer,Depth_m,UnitWeight\n"
            "Top,2.5,18.2\n"
            "Bottom,6.0,20.1\n\n"
            "| Param | Symbol |\n"
            "| --- | --- |\n"
            "| Cohesion | c |\n"
        )
        compiled = csg.compile_study_guide(md, layout_mode="standard")
        self.assertEqual(compiled["title"], "Geotechnical Summary")
        self.assertEqual(compiled["sanitized_csv_count"], 2)
        self.assertGreaterEqual(compiled["repaired_latex_count"], 1)
        self.assertEqual(len(compiled["tables"]), 3)
        self.assertEqual(compiled["tables"][0]["headers"], ["Soil", "Phi_deg", "c_kPa"])
        self.assertEqual(compiled["tables"][1]["rows"][0], ["Top", "2.5", "18.2"])
        self.assertGreaterEqual(len(compiled["omml_blocks"]), 1)
        for omml in compiled["omml_blocks"]:
            ET.fromstring(omml)

    def test_anki_paper_layout_and_image_slot_resolution(self) -> None:
        md = (
            "# Consolidation\n"
            "- Primary consolidation: Pore water pressure dissipates over time.\n"
            "![Consolidation Curve](SOURCE_IMAGE_1)\n"
            "SOURCE_IMAGE_2\n"
        )
        manifest = {
            "slides": [
                {
                    "slot": "SOURCE_IMAGE_1",
                    "image_path": "slides/slide_04.png",
                    "slide_number": 4,
                    "caption": "e vs log(sigma') curve",
                }
            ]
        }
        compiled = csg.compile_study_guide(md, layout_mode="anki_paper", slide_manifest=manifest)
        self.assertEqual(compiled["layout_mode"], "anki_paper")
        self.assertGreaterEqual(len(compiled["anki_cards"]), 1)
        self.assertEqual(len(compiled["resolved_images"]), 1)
        self.assertEqual(compiled["resolved_images"][0]["slot"], "SOURCE_IMAGE_1")
        self.assertEqual(compiled["unresolved_images"], ["SOURCE_IMAGE_2"])


class HybridRetrievalAndPass2PatchTests(unittest.TestCase):
    def test_stdlib_fallback_retrieval_and_dependency_check(self) -> None:
        deps = csg.check_retrieval_dependencies()
        self.assertIn("available", deps)
        self.assertIn("guidance", deps)

        corpus = [
            {"slot": "SOURCE_IMAGE_1", "slide_number": 4, "text": "Mohr Coulomb failure envelope shear strength"},
            {"slot": "SOURCE_IMAGE_2", "slide_number": 9, "text": "Terzaghi consolidation settlement time factor"},
        ]
        hits = csg.hybrid_retrieve("Mohr Coulomb shear strength", corpus, top_k=2, force_stdlib=True)
        self.assertEqual(hits[0]["slide_number"], 4)
        self.assertEqual(hits[0]["engine"], "stdlib_fallback")
        self.assertGreaterEqual(hits[0]["confidence"], 0.80)

    def test_pass2_patch_payload_filters_only_flagged_slots_and_threshold(self) -> None:
        study_text = (
            "This verified line has no markers and must be skipped.\n"
            "Mohr Coulomb failure envelope equation [CHECK SLIDE #]\n"
            "Unrelated quantum chromodynamics tensor [UNVERIFIED]\n"
            "Diagram reference SOURCE_IMAGE_1\n"
        )
        manifest = {
            "slides": [
                {
                    "slot": "SOURCE_IMAGE_1",
                    "slide_number": 12,
                    "text": "Mohr Coulomb failure envelope equation",
                    "image_path": "slides/slide_12.png",
                }
            ]
        }
        payload = csg.build_pass2_patch_payload(
            study_text,
            slide_manifest=manifest,
            confidence_threshold=0.80,
            force_stdlib=True,
        )
        self.assertEqual(payload["schema_version"], "pass2_patch_v1")
        self.assertEqual(payload["confidence_threshold"], 0.80)
        self.assertEqual(payload["skipped_clean_lines"], 1)
        self.assertEqual(payload["total_flagged_slots"], 3)
        self.assertEqual(len(payload["patches"]), 2)
        self.assertEqual(len(payload["below_threshold_slots"]), 1)
        self.assertEqual(payload["below_threshold_slots"][0]["slot_types"], ["UNVERIFIED"])
        for patch in payload["patches"]:
            self.assertGreaterEqual(patch["best_confidence"], 0.80)


class CheatSheetAndComplianceTests(unittest.TestCase):
    def _sample_sections(self) -> list[dict[str, object]]:
        return [
            {
                "title": "Effective Stress",
                "items": [
                    "$\\sigma' = \\sigma - u$ (FS Pg. 2)",
                    "Capillary rise $h_c = \\frac{4 T_s}{\\gamma_w d}$ [MEM]",
                ],
                "note": "Valid for saturated and partially saturated soils.",
            },
            {
                "title": "Shear Strength",
                "items": [
                    "$\\tau_f = c' + \\sigma' \\tan(\\phi')$ (FS Pg. 4)",
                    "Undrained clay: $\\phi_u = 0$, $\\tau_f = s_u$ [MEM]",
                ],
                "note": "Check drained vs undrained loading rate.",
            },
        ]

    def test_print_default_geometry_tokens_and_filename(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = csg.generate_cheat_sheet(
                course_code="CVG4181",
                sections=self._sample_sections(),
                mode="print_default",
                output_dir=Path(tmp),
            )
            self.assertEqual(res["filename"], "CVG4181_Final_Exam_Cheat_Sheet_Print_Ready_2Page.pdf")
            tex = res["tex_source"]
            self.assertIn("letterpaper, landscape, left=4.5mm, right=4.5mm, top=4.2mm, bottom=4.2mm", tex)
            self.assertIn("\\begin{multicols}{3}", tex)
            self.assertIn("\\fontsize{6.45pt}{7.4pt}", tex)
            self.assertIn("4.85pt", tex)
            self.assertIn("colback=white", tex)
            self.assertIn("boxrule=1.5pt", tex)
            self.assertIn("boxrule=1.35pt", tex)
            self.assertIn("(Page 1/2)", tex)
            self.assertIn("(Page 2/2)", tex)
            self.assertIn("(FS Pg. 2)", tex)
            self.assertIn("[MEM]", tex)
            self.assertTrue(Path(res["tex_path"]).is_file())

    def test_digital_and_standalone_modes(self) -> None:
        res_dig = csg.generate_cheat_sheet("CVG4181", self._sample_sections(), mode="digital")
        self.assertEqual(res_dig["filename"], "CVG4181_Final_Exam_Cheat_Sheet_Digital.pdf")
        self.assertIn("letterpaper, portrait", res_dig["tex_source"])
        self.assertIn("\\begin{multicols}{2}", res_dig["tex_source"])

        res_sa = csg.generate_cheat_sheet("CVG4181", self._sample_sections(), mode="print_standalone")
        self.assertEqual(res_sa["filename"], "CVG4181_Standalone_Print_Ready_2Page.pdf")
        self.assertIn("letterpaper, landscape", res_sa["tex_source"])
        self.assertIn("\\begin{multicols}{3}", res_sa["tex_source"])

    def test_uottawa_exam_compliance_linter_rejects_violations(self) -> None:
        bad_text = (
            "Example: Calculate stress = 2.5 * 9.81 = 24.5\n"
            "[diagram: footing width 50 kN and 25 MPa]\n"
            "See MT1 Q3 and Final Q1 for details.\n"
        )
        lint = csg.lint_uottawa_exam_compliance(bad_text)
        self.assertFalse(lint["compliant"])
        rules = {v["rule"] for v in lint["violations"]}
        self.assertIn("worked_numerical_example", rules)
        self.assertIn("numeric_diagram_value", rules)
        self.assertIn("past_exam_tag", rules)

        with self.assertRaises(ValueError):
            csg.generate_cheat_sheet(
                "CVG4181",
                [{"title": "Bad", "items": ["MT1 Q3: P = 50 kN"]}],
                mode="print_default",
                enforce_compliance=True,
            )

    def test_cli_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            notes = root / "notes.md"
            notes.write_text("# Topic\nEquation $\\alpha + \\beta$ [CHECK SLIDE #]\n", encoding="utf-8")
            patch_out = root / "patch.json"
            rc = csg.main(["pass2-patch", "--input", str(notes), "--output", str(patch_out)])
            self.assertEqual(rc, 0)
            self.assertTrue(patch_out.is_file())


class RepoInvariantsTests(unittest.TestCase):
    def test_no_em_or_en_dashes_or_forbidden_naming(self) -> None:
        forbidden_term = "Play" + "book"
        for rel in ("scripts/compile_study_guide.py", "tests/test_study_compilers.py"):
            content = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("\u2014", content, f"Em-dash found in {rel}")
            self.assertNotIn("\u2013", content, f"En-dash found in {rel}")
            self.assertNotIn(forbidden_term, content, f"Forbidden term found in {rel}")

    @unittest.skipIf(
        importlib.util.find_spec("pdf_slide_indexer") is None,
        "pdf_slide_indexer.py not yet present in scripts/",
    )
    def test_pdf_slide_indexer_interface(self) -> None:
        import pdf_slide_indexer  # type: ignore[import-not-found]

        self.assertTrue(hasattr(pdf_slide_indexer, "__file__"))

    def test_normalize_slide_manifest_reads_figures_and_figure_id(self) -> None:
        manifest = {"figures": [{"figure_id": "fig_0001", "path": "fig1.png"}]}
        normalized = csg._normalize_slide_manifest(manifest)
        self.assertIn("fig_0001", normalized)
        self.assertIn("SOURCE_IMAGE_1", normalized)
        self.assertEqual(normalized["SOURCE_IMAGE_1"]["path"], "fig1.png")


if __name__ == "__main__":
    unittest.main()
