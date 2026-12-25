#!/usr/bin/env python3
"""Sanitized global Drive and Sheets sync helper for workspace deliverables.

Designed to run inside an isolated user virtual environment with:
    google-auth, google-auth-oauthlib, requests, truststore, certifi
"""

from __future__ import annotations

import argparse
import base64
import ctypes
import hashlib
import importlib.util
import json
import mimetypes
import os
import re
import ssl
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    import ctypes.wintypes

SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/spreadsheets",
]

RESOURCES_REL_PATH = Path("deliverables") / "PROJECT_RESOURCES.md"
LEDGER_REL_PATH = Path(".sync_staging") / "session_ledger.md"
BINDING_REL_PATH = Path(".sync_staging") / "pipeline_binding.json"
CACHE_REL_PATH = Path(".sync_staging") / "drive_sync_cache.json"

TABLE_COLUMNS = [
    "Resource ID",
    "Relative Path",
    "Type",
    "Status",
    "Last Updated",
    "Purpose & Callable Summary",
    "Drive Link / File ID",
    "Notes",
]

DEFAULT_TOKEN_PATH = Path.home() / ".gemini" / "config" / "auth" / "token.dpapi.json"
DEFAULT_CLIENT_SECRET_PATH = Path.home() / ".gemini" / "config" / "auth" / "client_secret.json"


if sys.platform == "win32":
    class _DataBlob(ctypes.Structure):
        """Windows CryptoAPI DATA_BLOB structure."""

        _fields_ = [
            ("cbData", ctypes.wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_byte)),
        ]


def _dpapi_protect(raw_bytes: bytes) -> bytes:
    """Encrypt bytes using Windows DPAPI CryptProtectData."""
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(raw_bytes)
    in_blob = _DataBlob(len(raw_bytes), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_byte)))
    out_blob = _DataBlob()
    if not crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "global_drive_sync_token",
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    ):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(cipher_bytes: bytes) -> bytes:
    """Decrypt bytes using Windows DPAPI CryptUnprotectData."""
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(cipher_bytes)
    in_blob = _DataBlob(len(cipher_bytes), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_byte)))
    out_blob = _DataBlob()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    ):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def save_protected_token(token_path: Path, token_json: str) -> None:
    """Persist OAuth token JSON using Windows DPAPI or 0600 fallback on non-Windows."""
    token_path.parent.mkdir(parents=True, exist_ok=True)
    raw = token_json.encode("utf-8")
    if sys.platform == "win32":
        wrapped = {
            "format": "dpapi-v1",
            "payload": base64.b64encode(_dpapi_protect(raw)).decode("ascii"),
        }
    else:
        wrapped = {
            "format": "plain-v1",
            "payload": base64.b64encode(raw).decode("ascii"),
        }
    token_path.write_text(json.dumps(wrapped, indent=2) + "\n", encoding="utf-8")
    if sys.platform != "win32":
        os.chmod(token_path, 0o600)


def load_protected_token(token_path: Path) -> str | None:
    """Load OAuth token JSON from DPAPI or fallback container."""
    if not token_path.exists():
        return None
    data = json.loads(token_path.read_text(encoding="utf-8"))
    fmt = data.get("format")
    payload = base64.b64decode(data["payload"])
    if fmt == "dpapi-v1":
        if sys.platform != "win32":
            raise RuntimeError("DPAPI token cannot be decrypted on non-Windows host.")
        return _dpapi_unprotect(payload).decode("utf-8")
    if fmt == "plain-v1":
        return payload.decode("utf-8")
    raise ValueError(f"Unsupported token container format: {fmt}")


def _init_tls() -> str:
    """Inject OS trust store if available and return certifi CA bundle path."""
    import certifi

    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        pass
    return certifi.where()


def get_credentials(client_secret_path: Path, token_path: Path):
    """Obtain valid Google OAuth credentials with DPAPI-backed token storage."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = None
    stored_json = load_protected_token(token_path)
    if stored_json:
        creds = Credentials.from_authorized_user_info(json.loads(stored_json), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not client_secret_path.exists():
                raise FileNotFoundError(
                    f"Missing OAuth client secrets file: {client_secret_path}"
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_path), SCOPES)
            creds = flow.run_local_server(port=0)
        save_protected_token(token_path, creds.to_json())
    return creds


def sha256_file(file_path: Path) -> str:
    """Compute hex SHA-256 digest of a file in 1 MiB chunks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _sanitize_cell(value: str) -> str:
    """Normalize Markdown table cell text and strip em/en-dashes."""
    cleaned = value.replace("\u2014", "-").replace("\u2013", "-")
    return cleaned.replace("|", "/").replace("\n", " ").strip()


def read_resources_table(resources_path: Path) -> list[dict[str, str]]:
    """Parse 8-column deliverables/PROJECT_RESOURCES.md into row dicts."""
    if not resources_path.exists():
        return []
    rows: list[dict[str, str]] = []
    for line in resources_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        parts = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(parts) != len(TABLE_COLUMNS):
            continue
        if parts[0] == "Resource ID" or all(set(p) <= {"-", ":"} for p in parts):
            continue
        rows.append(dict(zip(TABLE_COLUMNS, parts)))
    return rows


def write_resources_table(resources_path: Path, rows: list[dict[str, str]]) -> None:
    """Write rows back to deliverables/PROJECT_RESOURCES.md in 8-column format."""
    resources_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Project Resources",
        "",
        "| " + " | ".join(TABLE_COLUMNS) + " |",
        "| " + " | ".join(["---"] * len(TABLE_COLUMNS)) + " |",
    ]
    for row in rows:
        cells = [_sanitize_cell(row.get(col, "")) for col in TABLE_COLUMNS]
        lines.append("| " + " | ".join(cells) + " |")
    resources_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _next_resource_id(rows: list[dict[str, str]]) -> str:
    """Generate next sequential RES-NNN identifier."""
    max_num = 0
    for row in rows:
        match = re.match(r"^RES-(\d+)$", row.get("Resource ID", "").strip())
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"RES-{max_num + 1:03d}"


def append_session_ledger(workspace: Path, message: str) -> None:
    """Append a single UTC-timestamped line to .sync_staging/session_ledger.md."""
    ledger_path = workspace / LEDGER_REL_PATH
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry = f"- [{stamp}] {_sanitize_cell(message)}\n"
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(entry)


def register_resource(
    workspace: Path,
    rel_path: str,
    res_type: str,
    purpose: str,
    status: str = "Active",
    notes: str = "",
) -> dict[str, str]:
    """Register or update a deliverable row in PROJECT_RESOURCES.md."""
    resources_path = workspace / RESOURCES_REL_PATH
    rows = read_resources_table(resources_path)
    norm_rel = rel_path.replace("\\", "/").lstrip("./")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    existing = next((r for r in rows if r["Relative Path"] == norm_rel), None)
    if existing:
        existing["Type"] = res_type or existing["Type"]
        existing["Status"] = status
        existing["Last Updated"] = today
        existing["Purpose & Callable Summary"] = purpose or existing["Purpose & Callable Summary"]
        if notes:
            existing["Notes"] = notes
        target = existing
    else:
        target = {
            "Resource ID": _next_resource_id(rows),
            "Relative Path": norm_rel,
            "Type": res_type,
            "Status": status,
            "Last Updated": today,
            "Purpose & Callable Summary": purpose,
            "Drive Link / File ID": "",
            "Notes": notes,
        }
        rows.append(target)

    write_resources_table(resources_path, rows)
    append_session_ledger(
        workspace,
        f"Registered {target['Resource ID']} ({norm_rel}) as {status}",
    )
    return target


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _extract_drive_id(cell: str) -> str:
    """Extract a Drive file ID from either a bare ID or a Google Drive URL."""
    val = cell.strip()
    if not val:
        return ""
    match = re.search(r"/d/([A-Za-z0-9_-]{10,})", val)
    if match:
        return match.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{10,}", val):
        return val
    return ""


def _drive_find_by_name(session, headers: dict[str, str], folder_id: str, name: str) -> dict[str, Any] | None:
    escaped = name.replace("\\", "\\\\").replace("'", "\\'")
    query = f"name = '{escaped}' and '{folder_id}' in parents and trashed = false"
    resp = session.get(
        "https://www.googleapis.com/drive/v3/files",
        headers=headers,
        params={"q": query, "fields": "files(id,name,sha256Checksum,webViewLink)"},
        timeout=30,
    )
    resp.raise_for_status()
    files = resp.json().get("files", [])
    return files[0] if files else None


def _drive_multipart_upload(
    session,
    headers: dict[str, str],
    file_path: Path,
    folder_id: str,
    existing_id: str = "",
) -> dict[str, Any]:
    mime_type, _ = mimetypes.guess_type(file_path.name)
    mime_type = mime_type or "application/octet-stream"
    metadata: dict[str, Any] = {"name": file_path.name}
    if not existing_id:
        metadata["parents"] = [folder_id]

    files = {
        "metadata": ("metadata.json", json.dumps(metadata), "application/json; charset=UTF-8"),
        "file": (file_path.name, file_path.read_bytes(), mime_type),
    }
    if existing_id:
        url = f"https://www.googleapis.com/upload/drive/v3/files/{existing_id}"
        resp = session.patch(
            url,
            headers=headers,
            params={"uploadType": "multipart", "fields": "id,webViewLink,sha256Checksum"},
            files=files,
            timeout=120,
        )
    else:
        url = "https://www.googleapis.com/upload/drive/v3/files"
        resp = session.post(
            url,
            headers=headers,
            params={"uploadType": "multipart", "fields": "id,webViewLink,sha256Checksum"},
            files=files,
            timeout=120,
        )
    resp.raise_for_status()
    return resp.json()


def _ensure_sheet_tab(session, headers: dict[str, str], sheet_id: str, tab_name: str) -> None:
    resp = session.get(
        f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}",
        headers=headers,
        params={"fields": "sheets.properties.title"},
        timeout=30,
    )
    resp.raise_for_status()
    titles = {s["properties"]["title"] for s in resp.json().get("sheets", [])}
    if tab_name in titles:
        return
    add_resp = session.post(
        f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}:batchUpdate",
        headers=headers,
        json={"requests": [{"addSheet": {"properties": {"title": tab_name}}}]},
        timeout=30,
    )
    add_resp.raise_for_status()


def _mirror_resources_sheet(
    session,
    headers: dict[str, str],
    sheet_id: str,
    rows: list[dict[str, str]],
) -> None:
    tab_name = "Project_Resources"
    _ensure_sheet_tab(session, headers, sheet_id, tab_name)
    values = [TABLE_COLUMNS]
    for row in rows:
        values.append([_sanitize_cell(row.get(col, "")) for col in TABLE_COLUMNS])

    clear_resp = session.post(
        f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/{tab_name}!A:H:clear",
        headers=headers,
        timeout=30,
    )
    clear_resp.raise_for_status()

    end_row = len(values)
    put_resp = session.put(
        f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/{tab_name}!A1:H{end_row}",
        headers=headers,
        params={"valueInputOption": "USER_ENTERED"},
        json={"values": values},
        timeout=30,
    )
    put_resp.raise_for_status()


def sync_workspace(
    workspace: Path,
    client_secret_path: Path,
    token_path: Path,
    dry_run: bool = False,
) -> int:
    """Sync registered deliverables to Google Drive (SHA-256 idempotent) and Sheets."""
    binding = _load_json(workspace / BINDING_REL_PATH)
    if not binding:
        raise FileNotFoundError(f"Missing binding file: {workspace / BINDING_REL_PATH}")

    folder_id = binding.get("drive_deliverables_folder_id", "")
    sheet_id = binding.get("build_tracker_sheet_id", "")
    resources_path = workspace / RESOURCES_REL_PATH
    rows = read_resources_table(resources_path)
    cache_path = workspace / CACHE_REL_PATH
    cache = _load_json(cache_path)

    workspace_root = workspace.resolve()
    planned_uploads: list[tuple[dict[str, str], Path, str]] = []
    skipped = 0
    for row in rows:
        if row.get("Status", "").lower() == "archived":
            continue
        rel = row.get("Relative Path", "").strip()
        if not rel:
            continue
        local_file = (workspace_root / rel).resolve()
        if not local_file.is_relative_to(workspace_root):
            print(f"[skip] Path escapes workspace root: {rel}", file=sys.stderr)
            continue
        if not local_file.is_file():
            continue
        local_sha = sha256_file(local_file)
        cached_entry = cache.get(rel, {})
        if cached_entry.get("sha256") == local_sha and cached_entry.get("file_id"):
            skipped += 1
            continue
        planned_uploads.append((row, local_file, local_sha))

    if dry_run:
        print(
            f"[dry-run] rows={len(rows)} uploads_needed={len(planned_uploads)} "
            f"sha256_skipped={skipped} sheet_mirror={'yes' if sheet_id else 'no'}"
        )
        for row, local_file, local_sha in planned_uploads:
            print(f"[dry-run] upload {row['Resource ID']}: {local_file.name} ({local_sha[:12]})")
        return 0

    import requests

    ca_bundle = _init_tls()
    creds = get_credentials(client_secret_path, token_path)
    headers = {"Authorization": f"Bearer {creds.token}"}
    session = requests.Session()
    session.verify = ca_bundle

    uploaded = 0
    if folder_id and planned_uploads:
        for row, local_file, local_sha in planned_uploads:
            rel = row["Relative Path"]
            existing_id = _extract_drive_id(row.get("Drive Link / File ID", "")) or cache.get(rel, {}).get("file_id", "")
            if not existing_id:
                remote = _drive_find_by_name(session, headers, folder_id, local_file.name)
                if remote:
                    existing_id = remote["id"]
                    if remote.get("sha256Checksum") == local_sha:
                        cache[rel] = {"sha256": local_sha, "file_id": existing_id}
                        row["Drive Link / File ID"] = remote.get("webViewLink") or existing_id
                        skipped += 1
                        continue
            result = _drive_multipart_upload(session, headers, local_file, folder_id, existing_id)
            file_id = result["id"]
            cache[rel] = {"sha256": local_sha, "file_id": file_id}
            row["Drive Link / File ID"] = result.get("webViewLink") or file_id
            row["Last Updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            uploaded += 1

        write_resources_table(resources_path, rows)
        _save_json(cache_path, cache)

    if sheet_id:
        _mirror_resources_sheet(session, headers, sheet_id, rows)

    append_session_ledger(
        workspace,
        f"Synced deliverables: uploaded={uploaded}, sha256_skipped={skipped}, sheet_rows={len(rows)}",
    )
    print(f"Synced: uploaded={uploaded}, sha256_skipped={skipped}, sheet_rows={len(rows)}")
    return 0


def run_doctor(workspace: Path, client_secret_path: Path, token_path: Path) -> int:
    """Run read-only pre-flight checks with zero personal paths or IDs."""
    fatal = False

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if sys.version_info >= (3, 10):
        print(f"[OK] Python {py_ver} (>= 3.10)")
    else:
        print(f"[FAIL] Python {py_ver} (< 3.10)")
        fatal = True

    optional_mods = (
        "google.auth",
        "google_auth_oauthlib",
        "requests",
        "truststore",
        "certifi",
    )
    installed: set[str] = set()
    for mod in optional_mods:
        try:
            spec = importlib.util.find_spec(mod)
        except ModuleNotFoundError:
            spec = None
        if spec is not None:
            installed.add(mod)
            print(f"[OK] Dependency {mod}")
        else:
            print(f"[WARN] Dependency {mod} not installed")

    if sys.platform == "win32":
        try:
            probe = b"doctor-probe"
            if _dpapi_unprotect(_dpapi_protect(probe)) == probe:
                print("[OK] Windows DPAPI round-trip")
            else:
                print("[FAIL] Windows DPAPI round-trip mismatch")
                fatal = True
        except Exception as exc:
            print(f"[FAIL] Windows DPAPI round-trip: {type(exc).__name__}")
            fatal = True
    else:
        print("[OK] DPAPI skipped (non-Windows platform)")

    try:
        if "certifi" in installed:
            ca_bundle = _init_tls()
            if ca_bundle:
                print("[OK] TLS CA bundle initialized (certifi)")
            else:
                print("[FAIL] TLS CA bundle empty")
                fatal = True
        else:
            ssl.create_default_context()
            print("[OK] TLS default SSLContext initialized (stdlib)")
    except Exception as exc:
        print(f"[FAIL] TLS initialization: {type(exc).__name__}")
        fatal = True

    readiness = (
        ("client_secret.json", client_secret_path.exists()),
        ("token.dpapi.json", token_path.exists()),
        (".sync_staging/pipeline_binding.json", (workspace / BINDING_REL_PATH).exists()),
    )
    for label, present in readiness:
        tag = "[OK]" if present else "[WARN]"
        state = "present" if present else "missing"
        print(f"{tag} Config {label}: {state}")

    return 1 if fatal else 0


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Global Drive and Sheets sync tool for workspace deliverables."
    )
    parser.add_argument("--workspace", type=Path, default=Path.cwd(), help="Workspace root directory")
    parser.add_argument("--client-secret", type=Path, default=DEFAULT_CLIENT_SECRET_PATH, help="OAuth client_secret.json path")
    parser.add_argument("--token-path", type=Path, default=DEFAULT_TOKEN_PATH, help="DPAPI-protected token path")
    parser.add_argument("--register", action="store_true", help="Register or update a deliverable in PROJECT_RESOURCES.md")
    parser.add_argument("--path", default="", help="Relative deliverable path for --register")
    parser.add_argument("--type", dest="res_type", default="Document", help="Deliverable type for --register")
    parser.add_argument("--purpose", default="", help="Purpose and callable summary for --register")
    parser.add_argument("--status", default="Active", help="Status for --register")
    parser.add_argument("--notes", default="", help="Optional notes for --register")
    parser.add_argument("--sync", action="store_true", help="Upload changed binaries and mirror Project_Resources sheet")
    parser.add_argument("--dry-run", action="store_true", help="Preview sync actions without modifying Drive or Sheets")
    parser.add_argument("--doctor", action="store_true", help="Run read-only pre-flight environment checks")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    workspace = args.workspace.resolve()

    if args.doctor:
        return run_doctor(
            workspace=workspace,
            client_secret_path=args.client_secret,
            token_path=args.token_path,
        )

    if args.register:
        if not args.path:
            parser.error("--register requires --path")
        row = register_resource(
            workspace=workspace,
            rel_path=args.path,
            res_type=args.res_type,
            purpose=args.purpose,
            status=args.status,
            notes=args.notes,
        )
        print(f"Registered {row['Resource ID']}: {row['Relative Path']}")
        if not args.sync:
            return 0

    if args.sync:
        return sync_workspace(
            workspace=workspace,
            client_secret_path=args.client_secret,
            token_path=args.token_path,
            dry_run=args.dry_run,
        )

    if not args.register and not args.sync and not args.doctor:
        parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
