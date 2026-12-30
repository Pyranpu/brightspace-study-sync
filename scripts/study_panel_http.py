#!/usr/bin/env python3
"""Pure stdlib HTTP, stdio JSON-RPC framing, and loopback security helpers."""

from __future__ import annotations

import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from pathlib import Path
import select
import tempfile
from typing import Any, BinaryIO
from urllib.parse import urlparse

import policy_core


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _read_exact(stream: BinaryIO, n: int) -> bytes:
    chunks: list[bytes] = []
    remaining = n
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_message(stream: BinaryIO) -> tuple[dict[str, Any] | None, str | None]:
    """Read one JSON-RPC message, auto-detecting LSP Content-Length or newline framing."""
    while True:
        line = stream.readline()
        if not line:
            return None, None
        stripped = line.strip()
        if not stripped:
            continue

        if stripped.startswith(b"{") or stripped.startswith(b"["):
            return json.loads(stripped.decode("utf-8")), "newline"

        headers: dict[str, str] = {}
        current = line
        while current not in (b"\r\n", b"\n", b""):
            decoded = current.decode("ascii", errors="replace").strip()
            if ":" in decoded:
                k, v = decoded.split(":", 1)
                headers[k.strip().lower()] = v.strip()
            current = stream.readline()
            if not current:
                return None, None

        length_str = headers.get("content-length")
        if not length_str:
            raise ValueError("Missing Content-Length header")
        body = _read_exact(stream, int(length_str))
        if len(body) < int(length_str):
            return None, None
        return json.loads(body.decode("utf-8")), "lsp"


def write_message(stream: BinaryIO, payload: dict[str, Any], framing: str) -> None:
    """Write one JSON-RPC message using the specified framing mode."""
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if framing == "lsp":
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        stream.write(header + encoded)
    else:
        stream.write(encoded + b"\n")
    stream.flush()


def is_loopback_host(host: str) -> bool:
    """Return True only for loopback hostnames or loopback IP addresses."""
    cleaned = str(host or "").strip().lower().strip("[]")
    if cleaned == "localhost":
        return True
    try:
        return ipaddress.ip_address(cleaned).is_loopback
    except ValueError:
        return False


def _inject_session_token(html_text: str, token: str) -> str:
    """Inject per-boot session token meta tag into GET / HTML without touching disk."""
    meta_tag = f'<meta name="bss-session-token" content="{token}">'
    if "</head>" in html_text:
        return html_text.replace("</head>", f"  {meta_tag}\n</head>", 1)
    return meta_tag + "\n" + html_text


def _is_valid_loopback_host_header(host_header: str, expected_port: int) -> bool:
    raw = str(host_header or "").strip().lower()
    if not raw:
        return False
    if raw.startswith("["):
        if "]" not in raw:
            return False
        host_part, rest = raw[1:].split("]", 1)
        port_part = rest[1:] if rest.startswith(":") else ""
    elif ":" in raw:
        host_part, port_part = raw.rsplit(":", 1)
    else:
        host_part, port_part = raw, ""
    if not is_loopback_host(host_part):
        return False
    if port_part and port_part != str(expected_port):
        return False
    return True


def _is_valid_loopback_origin(origin_header: str) -> bool:
    if not origin_header:
        return True
    parsed = urlparse(origin_header)
    if parsed.scheme not in {"http", "https"}:
        return False
    return is_loopback_host(parsed.hostname or "")


class StudyPanelHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], session_token: str, port: int) -> None:
        self.session_token = session_token
        self.bound_port = port
        super().__init__(server_address, StudyPanelHTTPHandler)


class StudyPanelHTTPHandler(BaseHTTPRequestHandler):
    server: StudyPanelHTTPServer

    @staticmethod
    def _mcp() -> Any:
        import study_panel_mcp  # noqa: PLC0415

        return study_panel_mcp

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _drain_unread_body(self) -> None:
        if self.command != "POST" or getattr(self, "_body_consumed", False):
            return
        self._body_consumed = True
        try:
            content_length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            content_length = 0
        remaining = min(max(content_length, 0), 65536)
        if remaining <= 0:
            return
        sock = getattr(self, "connection", None)
        if sock is None:
            return
        try:
            while remaining > 0:
                ready, _, _ = select.select([sock], [], [], 0.05)
                if not ready:
                    break
                chunk = sock.recv(min(4096, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
        except (OSError, ValueError):
            pass

    def _send_json(self, status: int, payload: dict[str, Any], cors_origin: str = "") -> None:
        if status >= 400:
            self.close_connection = True
            if status != 413:
                self._drain_unread_body()
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cors_origin:
            self.send_header("Access-Control-Allow-Origin", cors_origin)
            self.send_header("Vary", "Origin")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _reject_proxy_or_bad_host(self) -> bool:
        if (
            self.headers.get("X-Forwarded-For")
            or self.headers.get("Forwarded")
            or self.headers.get("X-Real-IP")
        ):
            self._send_json(403, {"error": "Proxy headers are forbidden on loopback server."})
            return True
        if not _is_valid_loopback_host_header(self.headers.get("Host", ""), self.server.bound_port):
            self._send_json(403, {"error": "Invalid Host header."})
            return True
        return False

    def _reject_extension_if_unsafe(self, require_token: bool = True) -> tuple[bool, str]:
        mcp = self._mcp()
        if self._reject_proxy_or_bad_host():
            return True, ""
        origin = (self.headers.get("Origin") or "").strip()
        cors_origin = ""
        if origin:
            if not mcp._CHROME_EXT_ORIGIN_RE.fullmatch(origin):
                self._send_json(403, {"error": "Forbidden Origin for extension endpoint."})
                return True, ""
            cors_origin = origin
        if require_token:
            token = (self.headers.get("X-BSS-Extension-Token") or "").strip()
            expected = mcp._load_or_create_extension_token()
            if not token or not hmac.compare_digest(token, expected):
                self._send_json(
                    403,
                    {"error": "Missing or invalid X-BSS-Extension-Token."},
                    cors_origin=cors_origin,
                )
                return True, cors_origin
        return False, cors_origin

    def do_OPTIONS(self) -> None:  # noqa: N802
        mcp = self._mcp()
        path = urlparse(self.path).path
        if not path.startswith("/api/extension/"):
            self._send_json(404, {"error": f"Not found: {path}"})
            return
        if self._reject_proxy_or_bad_host():
            return
        origin = (self.headers.get("Origin") or "").strip()
        if not origin or not mcp._CHROME_EXT_ORIGIN_RE.fullmatch(origin):
            self._send_json(403, {"error": "Forbidden CORS preflight Origin."})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-BSS-Extension-Token")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Vary", "Origin")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _reject_if_unsafe(self, require_token: bool = False) -> bool:
        if self._reject_proxy_or_bad_host():
            return True
        origin = self.headers.get("Origin", "")
        if origin and not _is_valid_loopback_origin(origin):
            self._send_json(403, {"error": "Invalid Origin header."})
            return True
        if require_token:
            token = self.headers.get("X-BSS-Token", "")
            if not token or not hmac.compare_digest(token, self.server.session_token):
                self._send_json(403, {"error": "Missing or invalid X-BSS-Token."})
                return True
        return False

    def do_HEAD(self) -> None:  # noqa: N802
        self._serve_get(send_body=False)

    def do_GET(self) -> None:  # noqa: N802
        self._serve_get(send_body=True)

    def _serve_get(self, send_body: bool = True) -> None:
        mcp = self._mcp()
        path = urlparse(self.path).path
        if path == "/api/extension/status":
            rejected, cors_origin = self._reject_extension_if_unsafe(require_token=True)
            if rejected:
                return
            self._send_json(
                200,
                {
                    "ok": True,
                    "paired": True,
                    "version": mcp._load_plugin_version(),
                    "port": self.server.bound_port,
                },
                cors_origin=cors_origin,
            )
            return
        if self._reject_if_unsafe(require_token=False):
            return
        if path == "/api/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "mode": "standalone",
                    "version": mcp._load_plugin_version(),
                    "port": self.server.bound_port,
                },
            )
            return
        if path in {"/", "/index.html"}:
            try:
                html_text = _inject_session_token(mcp.read_panel_html(), self.server.session_token)
            except OSError as exc:
                self._send_json(500, {"error": str(exc)})
                return
            body = html_text.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if send_body:
                self.wfile.write(body)
            return
        self._send_json(404, {"error": f"Not found: {path}"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/extension/import":
            self._handle_api_extension_import()
            return
        if self._reject_if_unsafe(require_token=True):
            return
        if path == "/api/tool":
            self._handle_api_tool()
            return
        if path == "/api/upload":
            self._handle_api_upload()
            return
        self._send_json(404, {"error": f"Not found: {path}"})

    def _handle_api_extension_import(self) -> None:
        mcp = self._mcp()
        rejected, cors_origin = self._reject_extension_if_unsafe(require_token=True)
        if rejected:
            return
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length."}, cors_origin=cors_origin)
            return
        if length <= 0:
            self._send_json(400, {"error": "Empty request body."}, cors_origin=cors_origin)
            return
        if length > mcp.MAX_EXTENSION_JSON_BYTES:
            self._send_json(413, {"error": "JSON body exceeds 64 KB limit."}, cors_origin=cors_origin)
            return
        self._body_consumed = True
        raw = self.rfile.read(length)
        content_type = self.headers.get("Content-Type") or ""
        auth_check = policy_core.check_auth_expiry_response(content_type, raw, status_code=200)
        if auth_check["expired"]:
            matched = auth_check["matched"]
            is_sso = matched != "non_json_content_type"
            status = 401 if is_sso else 400
            self._send_json(
                status,
                {"ok": False, "auth_expired": is_sso, "error": auth_check["reason"]},
                cors_origin=cors_origin,
            )
            return
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self._send_json(400, {"error": "Invalid JSON body."}, cors_origin=cors_origin)
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "JSON body must be an object."}, cors_origin=cors_origin)
            return
        try:
            file_raw = str(payload.get("file_path") or "").strip()
            src_path = mcp._validate_download_file_path(file_raw)
            source_url = str(payload.get("source_url") or "").strip()
            module_title = str(payload.get("module_title") or "")
            topic_title = str(payload.get("topic_title") or "")
            if mcp._is_excluded_extension_download(source_url, src_path.name, module_title, topic_title):
                raise PermissionError("Blocked excluded assessment or graded LTI file.")
            if mcp._is_brightspace_html_wrapper(source_url, src_path.name):
                raise ValueError(
                    "Rejected Brightspace HTML wrapper page (not a course file). "
                    "Open the course -> Content -> Table of Contents -> Download."
                )
            if src_path.suffix.lower() in {".html", ".htm"}:
                try:
                    with src_path.open("rb") as fh:
                        head_bytes = fh.read(16384)
                except OSError:
                    head_bytes = b""
                file_auth = policy_core.check_auth_expiry_response("text/html", head_bytes, status_code=200)
                if file_auth["expired"] and file_auth["matched"] not in {"html_non_json", "non_json_content_type"}:
                    self._send_json(
                        401,
                        {"ok": False, "auth_expired": True, "error": file_auth["reason"]},
                        cors_origin=cors_origin,
                    )
                    return

            if src_path.suffix.lower() == ".zip":
                zip_res = mcp._tool_app_import_brightspace_zip({
                    "zip_path": str(src_path),
                    "course_code": str(payload.get("course_code") or "").strip(),
                    "course_title": str(payload.get("course_title") or "").strip(),
                    "org_unit_id": str(payload.get("org_unit_id") or "").strip(),
                    "target_folder": str(payload.get("target_folder") or "").strip(),
                })
                summary = (zip_res.get("structuredContent") or {}).get("import_summary") or {}
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "status": "imported",
                        "course_code": summary.get("course_code", ""),
                        "course_dir": summary.get("course_dir", ""),
                        "extracted_count": summary.get("extracted_count", 0),
                    },
                    cors_origin=cors_origin,
                )
                return

            file_res = mcp._tool_app_import_brightspace_file(payload)
            self._send_json(200, {"ok": True, **file_res}, cors_origin=cors_origin)
        except PermissionError as exc:
            self._send_json(403, {"ok": False, "error": str(exc)}, cors_origin=cors_origin)
        except FileNotFoundError as exc:
            self._send_json(404, {"ok": False, "error": str(exc)}, cors_origin=cors_origin)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)}, cors_origin=cors_origin)
        except (OSError, RuntimeError) as exc:
            self._send_json(500, {"ok": False, "error": str(exc)}, cors_origin=cors_origin)

    def _handle_api_tool(self) -> None:
        mcp = self._mcp()
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length."})
            return
        if length <= 0 or length > 2 * 1024 * 1024:
            self._send_json(400, {"error": "Invalid request body size."})
            return
        self._body_consumed = True
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self._send_json(400, {"error": "Invalid JSON body."})
            return
        name = payload.get("name")
        args = payload.get("arguments") or {}
        if not isinstance(args, dict):
            self._send_json(400, {"error": "Tool arguments must be an object."})
            return
        handler = mcp.TOOL_HANDLERS.get(name)
        if handler is None:
            try:
                ext_res = mcp.extension_registry.invoke_mcp_tool(
                    str(name or ""),
                    args,
                    repo_root=mcp.SCRIPTS_DIR.parent,
                    course_dir=args.get("course_dir") or None,
                )
                self._send_json(
                    200,
                    mcp._ok_result(ext_res if isinstance(ext_res, dict) else {"ok": True, "result": ext_res}),
                )
            except LookupError:
                self._send_json(404, {"error": f"Unknown tool: {name}"})
            except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
                self._send_json(
                    200,
                    {
                        "content": [{"type": "text", "text": str(exc)}],
                        "structuredContent": {"error": str(exc)},
                        "isError": True,
                    },
                )
            return
        try:
            res = handler(args)
            self._send_json(200, res)
        except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
            self._send_json(
                200,
                {
                    "content": [{"type": "text", "text": str(exc)}],
                    "structuredContent": {"error": str(exc)},
                    "isError": True,
                },
            )

    def _handle_api_upload(self) -> None:
        mcp = self._mcp()
        action = (self.headers.get("X-BSS-Action") or "import_zip").strip().lower()
        if action not in {"import_zip", "compile_verify"}:
            self._send_json(400, {"error": f"Unsupported upload action: {action}"})
            return
        allowed_exts = {".zip"} if action == "import_zip" else mcp.ALLOWED_COMPILE_EXTS
        max_bytes = mcp.MAX_ZIP_UPLOAD_BYTES if action == "import_zip" else mcp.MAX_COMPILE_UPLOAD_BYTES
        try:
            safe_name, ext = mcp._sanitize_upload_filename(self.headers.get("X-BSS-Filename") or "", allowed_exts)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        try:
            content_len = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length."})
            return
        if content_len <= 0:
            self._send_json(400, {"error": "Empty upload body."})
            return
        if content_len > max_bytes:
            self._send_json(413, {"error": f"Upload exceeds max size ({max_bytes // (1024 * 1024)} MB)."})
            return

        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, prefix="bss_upload_", suffix=ext) as tmp:
                tmp_path = Path(tmp.name)
                remaining = content_len
                written = 0
                self._body_consumed = True
                while remaining > 0:
                    chunk = self.rfile.read(min(65536, remaining))
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > max_bytes:
                        self._send_json(413, {"error": "Upload size limit exceeded."})
                        return
                    tmp.write(chunk)
                    remaining -= len(chunk)

            if action == "import_zip":
                res = mcp._tool_app_import_brightspace_zip({
                    "zip_path": str(tmp_path),
                    "course_code": (self.headers.get("X-BSS-Course-Code") or "").strip()
                    or Path(safe_name).stem,
                    "target_folder": (self.headers.get("X-BSS-Target-Folder") or "").strip(),
                })
            else:
                res = mcp._tool_app_compile_verify({
                    "file_path": str(tmp_path),
                    "output_name": safe_name,
                    "course_dir": (self.headers.get("X-BSS-Course-Dir") or "").strip(),
                    "threshold": float(self.headers.get("X-BSS-Threshold") or "80"),
                    "ephemeral_upload": True,
                })
            self._send_json(200, res)
        except (ValueError, FileNotFoundError, OSError, RuntimeError) as exc:
            self._send_json(
                200,
                {
                    "content": [{"type": "text", "text": str(exc)}],
                    "structuredContent": {"error": str(exc)},
                    "isError": True,
                },
            )
        finally:
            if tmp_path is not None and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
