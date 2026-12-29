"""Hardening tests for Chrome Brightspace Bridge background.js."""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
BG_JS_PATH = REPO_ROOT / "extensions" / "chrome-brightspace-bridge" / "chrome-extension" / "background.js"
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _run_node(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node executable not available on PATH")
    proc = subprocess.run(
        [node, "-e", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=15,
    )
    if proc.returncode != 0:
        raise AssertionError(f"Node script failed ({proc.returncode}): {proc.stderr or proc.stdout}")
    return json.loads(proc.stdout)


class ChromeBridgeHardeningTests(unittest.TestCase):
    def test_get_only_guardrail_for_brightspace_valence(self) -> None:
        """Build-enforced static scan: no POST/PUT/PATCH/DELETE may target Brightspace/Valence URLs."""
        src = BG_JS_PATH.read_text(encoding="utf-8")
        # Extract every fetch(<target>, { ... }) block in background.js
        fetch_matches = list(re.finditer(r"\bfetch(?:Impl)?\s*\(\s*([^,]+),\s*\{([\s\S]*?)\}\s*\)", src))
        self.assertGreaterEqual(len(fetch_matches), 3, "Expected bridge + Valence fetch calls in background.js")

        mutating_re = re.compile(r'method\s*:\s*["\']?(POST|PUT|PATCH|DELETE)["\']?', re.IGNORECASE)
        brightspace_target_re = re.compile(r"(?i)(?:brightspace|d2l|valence|versionsUrl|origin)")

        for m in fetch_matches:
            target_expr = m.group(1).strip()
            opts_body = m.group(2)
            mut = mutating_re.search(opts_body)
            if mut:
                method = mut.group(1).upper()
                self.assertIsNone(
                    brightspace_target_re.search(target_expr),
                    f"Forbidden mutating HTTP {method} targeting Brightspace/Valence expression {target_expr!r}",
                )
                # The only allowed POST in background.js is the local Study Panel bridge import endpoint.
                self.assertEqual(
                    target_expr,
                    "endpoint",
                    f"Unexpected mutating HTTP {method} targeting {target_expr!r}",
                )
                self.assertIn(
                    "http://127.0.0.1:${cfg.port}/api/extension/import",
                    src,
                )

        # Ensure /d2l/api/versions/ probe explicitly specifies method: "GET"
        probe_idx = src.find("async function probeValenceVersions")
        self.assertGreaterEqual(probe_idx, 0)
        probe_slice = src[probe_idx:probe_idx + 1800]
        self.assertIn("/d2l/api/versions/", probe_slice)
        self.assertIn('method: "GET"', probe_slice)
        self.assertIsNone(mutating_re.search(probe_slice))

    def test_auth_expiry_detection_and_json_validation(self) -> None:
        bg_literal = json.dumps(str(BG_JS_PATH))
        script = f"""
const bg = require({bg_literal});
const cases = [
  ["valid_json", "application/json; charset=utf-8", '{{"ok": true}}', 200],
  ["shibboleth", "text/html; charset=utf-8", "<html><body>Shibboleth SSO</body></html>", 200],
  ["msonline", "text/html", "<html><script src='https://login.microsoftonline.com/x'></script></html>", 200],
  ["azure_ad", "text/html", "<html><body>Azure AD sign in</body></html>", 200],
  ["saml", "text/html", "<form><input name='SAMLRequest' value='xyz'/></form>", 200],
  ["title_sign_in", "text/html", "<html><head><title>Sign in</title></head></html>", 200],
  ["non_json", "text/plain", "oops", 200],
  ["http_401", "application/json", '{{"error":"nope"}}', 401],
];
const results = {{}};
for (const [name, ct, body, code] of cases) {{
  results[name] = bg.detectAuthExpiryResponse(ct, body, code);
}}

(async () => {{
  const ssoResp = {{
    ok: true,
    status: 200,
    headers: {{ get: (k) => (k.toLowerCase() === "content-type" ? "text/html" : "") }},
    text: async () => "<html><title>Sign in</title>SAMLRequest</html>",
  }};
  const badParsed = await bg.parseJsonResponseChecked(ssoResp, "test");
  const okResp = {{
    ok: true,
    status: 200,
    headers: {{ get: (k) => (k.toLowerCase() === "content-type" ? "application/json" : "") }},
    text: async () => '{{"status":"ok"}}',
  }};
  const okParsed = await bg.parseJsonResponseChecked(okResp, "test");
  console.log(JSON.stringify({{ results, badParsed, okParsed }}));
}})();
"""
        data = _run_node(script)
        self.assertFalse(data["results"]["valid_json"]["expired"])
        for name in ("shibboleth", "msonline", "azure_ad", "saml", "title_sign_in", "non_json", "http_401"):
            self.assertTrue(data["results"][name]["expired"], f"Expected expired for {name}")
            self.assertTrue(data["results"][name]["error"], f"Expected error message for {name}")
        self.assertFalse(data["badParsed"]["ok"])
        self.assertTrue(data["badParsed"]["authExpired"])
        self.assertIn("re-login", data["badParsed"]["error"].lower())
        self.assertTrue(data["okParsed"]["ok"])
        self.assertEqual(data["okParsed"]["data"], {"status": "ok"})

    def test_valence_version_negotiation_and_fallback(self) -> None:
        bg_literal = json.dumps(str(BG_JS_PATH))
        script = f"""
const bg = require({bg_literal});
(async () => {{
  const seen = [];
  const discovered = await bg.probeValenceVersions("https://uottawa.brightspace.com", {{
    fetchImpl: async (url, opts) => {{
      seen.push({{ url, method: opts && opts.method }});
      return {{
        ok: true,
        status: 200,
        headers: {{ get: () => "application/json" }},
        text: async () => JSON.stringify([
          {{ ProductCode: "lp", LatestVersion: "1.47", SupportedVersions: ["1.45", "1.46", "1.47"] }},
          {{ ProductCode: "le", LatestVersion: "1.75", SupportedVersions: ["1.72", "1.75"] }},
        ]),
      }};
    }},
  }});

  const ssoBlocked = await bg.probeValenceVersions("https://uottawa.brightspace.com", {{
    fetchImpl: async () => ({{
      ok: true,
      status: 200,
      headers: {{ get: () => "text/html" }},
      text: async () => "<html><title>Sign in</title>microsoftonline</html>",
    }}),
  }});

  const netFallback = await bg.probeValenceVersions("https://uottawa.brightspace.com", {{
    fetchImpl: async () => {{ throw new Error("offline"); }},
  }});

  const badOrigin = await bg.probeValenceVersions("http://uottawa.brightspace.com", {{
    fetchImpl: async () => {{ throw new Error("should not run"); }},
  }});

  const sampleUrl = bg.buildValenceUrl("https://uottawa.brightspace.com", "le", discovered.le, "12345/content/toc");
  console.log(JSON.stringify({{ seen, discovered, ssoBlocked, netFallback, badOrigin, sampleUrl }}));
}})();
"""
        data = _run_node(script)
        self.assertEqual(data["seen"], [{"url": "https://uottawa.brightspace.com/d2l/api/versions/", "method": "GET"}])
        self.assertTrue(data["discovered"]["ok"])
        self.assertEqual(data["discovered"]["source"], "discovered")
        self.assertEqual(data["discovered"]["lp"], "1.47")
        self.assertEqual(data["discovered"]["le"], "1.75")
        self.assertFalse(data["ssoBlocked"]["ok"])
        self.assertTrue(data["ssoBlocked"]["authExpired"])
        self.assertTrue(data["netFallback"]["ok"])
        self.assertEqual(data["netFallback"]["source"], "fallback")
        self.assertTrue(data["netFallback"]["candidates"]["lp"])
        self.assertTrue(data["netFallback"]["candidates"]["le"])
        self.assertFalse(data["badOrigin"]["ok"])
        self.assertEqual(
            data["sampleUrl"],
            "https://uottawa.brightspace.com/d2l/api/le/1.75/12345/content/toc",
        )

    def test_zero_em_or_en_dashes(self) -> None:
        for p in (BG_JS_PATH, Path(__file__).resolve()):
            txt = p.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", txt, f"Em dash found in {p}")
            self.assertNotIn("\u2013", txt, f"En dash found in {p}")

    def test_extension_import_content_type_and_auth_expiry_rejection(self) -> None:
        import study_panel_mcp

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            courses_root = tmp_path / "Courses"
            courses_root.mkdir()
            downloads_dir = tmp_path / "Downloads"
            downloads_dir.mkdir()
            sso_html = downloads_dir / "week1_sso.html"
            sso_html.write_text(
                "<html><head><title>Sign in</title></head><body>Shibboleth SAMLRequest</body></html>",
                encoding="utf-8",
            )
            server = study_panel_mcp.StudyPanelHTTPServer(
                ("127.0.0.1", 0),
                session_token="tok-session",
                port=0,
            )
            port = server.server_address[1]
            server.bound_port = port
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base_headers = {
                "Origin": "chrome-extension://abcdefghijklmnopabcdefghijklmnop",
                "X-BSS-Extension-Token": "tok-ext",
            }
            try:
                with (
                    mock.patch.object(study_panel_mcp, "_load_or_create_extension_token", return_value="tok-ext"),
                    mock.patch.object(
                        study_panel_mcp,
                        "_allowed_downloads_roots",
                        return_value=[downloads_dir.resolve()],
                    ),
                ):
                    def _post(body: bytes, content_type: str | None) -> tuple[int, dict]:
                        hdrs = dict(base_headers)
                        if content_type is not None:
                            hdrs["Content-Type"] = content_type
                        hdrs["Content-Length"] = str(len(body))
                        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                        try:
                            conn.request("POST", "/api/extension/import", body=body, headers=hdrs)
                            resp = conn.getresponse()
                            data = json.loads(resp.read().decode("utf-8"))
                            return resp.status, data
                        finally:
                            conn.close()

                    # 1. Non-JSON Content-Type rejected with 400
                    st, data = _post(b'{"file_path":"x"}', "text/plain")
                    self.assertEqual(st, 400)
                    self.assertFalse(data["ok"])
                    self.assertIn("application/json", data["error"])

                    # 2. HTML-200 Shibboleth body with text/html rejected with 401
                    st, data = _post(b"<html><body>Shibboleth SSO</body></html>", "text/html; charset=utf-8")
                    self.assertEqual(st, 401)
                    self.assertFalse(data["ok"])
                    self.assertTrue(data["auth_expired"])

                    # 3. Mislabeled application/json body containing Azure AD/SAML HTML rejected with 401
                    st, data = _post(
                        b"<html><head><title>Sign in</title></head><body>login.microsoftonline.com</body></html>",
                        "application/json",
                    )
                    self.assertEqual(st, 401)
                    self.assertFalse(data["ok"])
                    self.assertTrue(data["auth_expired"])

                    # 4. Imported .html file containing SAML/Shibboleth redirect rejected with 401
                    st, data = _post(
                        json.dumps({
                            "file_path": str(sso_html),
                            "source_url": "https://demo.brightspace.com/content/enforced/123/week1_sso.html",
                            "course_code": "TEST101",
                        }).encode("utf-8"),
                        "application/json",
                    )
                    self.assertEqual(st, 401)
                    self.assertFalse(data["ok"])
                    self.assertTrue(data["auth_expired"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
