"""Unit tests for scripts/zotero_sync.py (mocked network, zero live HTTP)."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import zotero_sync  # noqa: E402

W_NS = zotero_sync.W_NS


class ZoteroSyncTests(unittest.TestCase):
    def test_endpoint_enforcement_and_localhost_rejection(self) -> None:
        self.assertEqual(
            zotero_sync.validate_endpoint("http://127.0.0.1:23119/api"),
            "http://127.0.0.1:23119/api",
        )
        self.assertEqual(
            zotero_sync.validate_endpoint("http://127.0.0.1:23119/api/"),
            "http://127.0.0.1:23119/api",
        )

        for bad in (
            "http://localhost:23119/api",
            "http://LOCALHOST:23119/api",
            "https://127.0.0.1:23119/api",
            "http://127.0.0.1:8080/api",
            "http://192.168.1.10:23119/api",
            "http://127.0.0.1:23119/other",
            "",
        ):
            with self.assertRaises(ValueError, msg=f"Expected rejection for {bad!r}"):
                zotero_sync.validate_endpoint(bad)

    def test_mocked_zotero_api_item_and_collection_lookup(self) -> None:
        sample_items = [
            {
                "key": "ABCD1234",
                "data": {
                    "key": "ABCD1234",
                    "itemType": "journalArticle",
                    "title": "Unsaturated Slope Stability Under Rainfall",
                    "creators": [
                        {"firstName": "Joan", "lastName": "Berghuijs"},
                        {"firstName": "Alex", "lastName": "Mercer"},
                    ],
                    "date": "2025-04-01",
                    "DOI": "10.1000/geotech.2025.01",
                    "publicationTitle": "Canadian Geotechnical Journal",
                },
            }
        ]
        sample_collections = [{"key": "COL999", "data": {"name": "CVG 5161"}}]

        seen_urls: list[str] = []

        def fake_get(url: str, timeout: int = 5):
            seen_urls.append(url)
            if "/collections?" in url:
                return sample_collections
            return sample_items

        with mock.patch("zotero_sync._http_get_json", side_effect=fake_get):
            cols = zotero_sync.fetch_zotero_collections()
            self.assertEqual(len(cols), 1)
            self.assertEqual(cols[0]["key"], "COL999")

            res = zotero_sync.query_items_with_fallback(
                query="Unsaturated",
                collection_key="COL999",
            )

        self.assertEqual(res["source"], "zotero_local_api")
        self.assertFalse(res["offline"])
        self.assertEqual(res["count"], 1)
        item = res["items"][0]
        self.assertEqual(item["id"], "ABCD1234")
        self.assertEqual(item["type"], "article-journal")
        self.assertEqual(item["issued"], {"date-parts": [[2025]]})
        self.assertTrue(any(u.startswith("http://127.0.0.1:23119/api/") for u in seen_urls))
        self.assertTrue(any("/collections/COL999/items?" in u for u in seen_urls))

    def test_offline_fallback_to_csl_json_drop_file(self) -> None:
        csl_drop = [
            {
                "id": "fredlund1993",
                "type": "book",
                "title": "Soil Mechanics for Unsaturated Soils",
                "author": [
                    {"family": "Fredlund", "given": "D. G."},
                    {"family": "Rahardjo", "given": "H."},
                ],
                "issued": {"date-parts": [[1993]]},
            },
            {
                "id": "terzaghi1943",
                "type": "book",
                "title": "Theoretical Soil Mechanics",
                "author": [{"family": "Terzaghi", "given": "K."}],
                "issued": {"date-parts": [[1943]]},
            },
        ]

        with tempfile.TemporaryDirectory() as tmp:
            drop_path = Path(tmp) / "library.csl.json"
            drop_path.write_text(json.dumps(csl_drop), encoding="utf-8")

            with mock.patch(
                "zotero_sync._http_get_json",
                side_effect=urllib.error.URLError("Connection refused"),
            ):
                res = zotero_sync.query_items_with_fallback(
                    query="Fredlund",
                    csl_json_path=drop_path,
                )

        self.assertEqual(res["source"], "csl_json_fallback")
        self.assertTrue(res["offline"])
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["items"][0]["id"], "fredlund1993")

        with mock.patch(
            "zotero_sync._http_get_json",
            side_effect=urllib.error.URLError("Connection refused"),
        ):
            missing = zotero_sync.query_items_with_fallback(query="Fredlund")
        self.assertEqual(missing["source"], "offline_unavailable")
        self.assertEqual(missing["count"], 0)

    def test_emit_word_openxml_citation_field_structure(self) -> None:
        items = [
            {
                "id": "van_genuchten_1980",
                "type": "article-journal",
                "title": "A Closed-form Equation for Predicting Hydraulic Conductivity",
                "author": [{"family": "van Genuchten", "given": "M. Th."}],
                "issued": {"date-parts": [[1980]]},
                "DOI": "10.2136/sssaj1980.03615995004400050002x",
            }
        ]
        xml_str = zotero_sync.emit_word_citation_xml(items)
        root = ET.fromstring(xml_str)
        self.assertEqual(root.tag, f"{{{W_NS}}}p")

        runs = root.findall(f"{{{W_NS}}}r")
        self.assertEqual(len(runs), 5)

        fld_chars = [
            r.find(f"{{{W_NS}}}fldChar").attrib[f"{{{W_NS}}}fldCharType"]
            for r in (runs[0], runs[2], runs[4])
        ]
        self.assertEqual(fld_chars, ["begin", "separate", "end"])

        instr_elem = runs[1].find(f"{{{W_NS}}}instrText")
        self.assertIsNotNone(instr_elem)
        instr_text = (instr_elem.text or "").strip()
        prefix = "ADDIN ZOTERO_ITEM CSL_CITATION "
        self.assertTrue(instr_text.startswith(prefix))
        payload = json.loads(instr_text[len(prefix) :])

        self.assertIn("citationID", payload)
        self.assertEqual(payload["properties"]["formattedCitation"], "(van Genuchten, 1980)")
        self.assertEqual(len(payload["citationItems"]), 1)
        self.assertEqual(payload["citationItems"][0]["id"], "van_genuchten_1980")

        t_elem = runs[3].find(f"{{{W_NS}}}t")
        self.assertIsNotNone(t_elem)
        self.assertEqual(t_elem.text, "(van Genuchten, 1980)")

    def test_cli_emit_xml_and_reject_localhost(self) -> None:
        csl_drop = {
            "items": [
                {
                    "id": "smith2024",
                    "type": "article-journal",
                    "title": "Shear Strength of Unsaturated Clay",
                    "author": [
                        {"family": "Smith", "given": "A."},
                        {"family": "Lee", "given": "B."},
                        {"family": "Patel", "given": "C."},
                    ],
                    "issued": {"date-parts": [[2024]]},
                }
            ]
        }

        with tempfile.TemporaryDirectory() as tmp:
            drop_path = Path(tmp) / "drop.json"
            drop_path.write_text(json.dumps(csl_drop), encoding="utf-8")

            stdout_buf = io.StringIO()
            with mock.patch(
                "zotero_sync._http_get_json",
                side_effect=urllib.error.URLError("offline"),
            ), contextlib.redirect_stdout(stdout_buf):
                rc = zotero_sync.main(
                    ["--query", "Smith", "--csl-json", str(drop_path), "--emit-xml"]
                )
            self.assertEqual(rc, 0)
            parsed = ET.fromstring(stdout_buf.getvalue().strip())
            t_elem = parsed.find(f".//{{{W_NS}}}t")
            self.assertIsNotNone(t_elem)
            self.assertEqual(t_elem.text, "(Smith et al., 2024)")

        stderr_buf = io.StringIO()
        with contextlib.redirect_stderr(stderr_buf):
            bad_rc = zotero_sync.main(["--endpoint", "http://localhost:23119/api"])
        self.assertEqual(bad_rc, 2)
        self.assertIn("localhost", stderr_buf.getvalue().lower())


if __name__ == "__main__":
    unittest.main()
