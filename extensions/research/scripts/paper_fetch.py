#!/usr/bin/env python3
"""Paper Fetcher (BSS-013): workspace scaffolding, extension pre-flight, Gate 2 PDF validation, and Omni/ILL fallback."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

WORKSPACE_FOLDERS: tuple[str, ...] = (
    "01-Base-Papers",
    "02-Secondary-Sources",
    "03-Discovery-Reports",
    "drafts",
)

VALID_PROVIDER_TYPES: frozenset[str] = frozenset(
    {
        "open_access",
        "doi",
        "unpaywall",
        "institutional_library",
        "local_provider",
    }
)

VALID_AUTH_TYPES: frozenset[str] = frozenset(
    {
        "none",
        "api_key_header",
        "institutional_openurl",
        "browser_handoff",
    }
)

_HANDOFF_AUTH_TYPES: frozenset[str] = frozenset(
    {
        "institutional_openurl",
        "browser_handoff",
    }
)

_BASE_TIER_ALIASES: frozenset[str] = frozenset(
    {
        "01-base-papers",
        "01",
        "base",
        "base-paper",
        "base-papers",
        "base_paper",
        "base_papers",
        "primary",
        "core",
    }
)

_SECONDARY_TIER_ALIASES: frozenset[str] = frozenset(
    {
        "02-secondary-sources",
        "02",
        "secondary",
        "secondary-source",
        "secondary-sources",
        "secondary_source",
        "secondary_sources",
        "supporting",
    }
)

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "the",
        "of",
        "in",
        "on",
        "for",
        "to",
        "and",
        "or",
        "with",
        "by",
        "from",
        "at",
        "as",
        "into",
        "using",
        "via",
    }
)

_HTML_MARKERS: tuple[bytes, ...] = (
    b"<!doctype html",
    b"<html",
    b"<head",
    b"<title",
    b"<body",
)

_UNSAFE_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")

STATUS_NOT_CONFIGURED = (
    "Local Retrieval Extensions: Not Configured "
    "(using Open Access / DOI + Omni / ILL fallback)"
)

SCI_PLACEHOLDER_HOST_SUFFIX = ".placeholder.example"

SCI_SOURCE_CHAIN: tuple[dict[str, str], ...] = ()


def is_placeholder_url(url: str) -> bool:
    """Return True when a URL still points to an unconfigured placeholder host."""
    parsed = urllib.parse.urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    return host == "placeholder.example" or host.endswith(SCI_PLACEHOLDER_HOST_SUFFIX)


DEFAULT_POLITE_POOL_EMAIL = (
    "brightspace-study-sync-polite-pool@users.noreply.github.com"
)


def _read_email_from_json_config(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    for key in ("polite_pool_email", "unpaywall_email", "openalex_email", "email"):
        val = str(data.get(key) or "").strip()
        if val and "@" in val:
            return val
    user_block = data.get("user")
    if isinstance(user_block, dict):
        val = str(user_block.get("email") or "").strip()
        if val and "@" in val:
            return val
    return None


def _read_git_user_email() -> str | None:
    try:
        proc = subprocess.run(
            ["git", "config", "user.email"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        candidate = (proc.stdout or "").strip()
        if proc.returncode == 0 and candidate and "@" in candidate:
            return candidate
    except (OSError, subprocess.SubprocessError):
        pass

    gitconfig = Path.home() / ".gitconfig"
    if gitconfig.is_file():
        try:
            in_user = False
            for raw_line in gitconfig.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw_line.strip()
                if not line or line.startswith(("#", ";")):
                    continue
                if line.startswith("[") and line.endswith("]"):
                    in_user = line[1:-1].strip().lower() == "user"
                    continue
                if in_user and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip().lower() == "email":
                        val = v.strip().strip('"').strip("'")
                        if val and "@" in val:
                            return val
        except OSError:
            pass
    return None


def resolve_polite_pool_email(
    explicit_email: str | None = None,
    *,
    config_paths: list[Path] | tuple[Path, ...] | None = None,
) -> str:
    """Resolve polite-pool email in priority order: CLI > env > local config/git > shared default."""
    explicit = (explicit_email or "").strip()
    if explicit:
        return explicit

    for env_var in ("UNPAYWALL_EMAIL", "OPENALEX_EMAIL"):
        env_val = os.environ.get(env_var, "").strip()
        if env_val:
            return env_val

    paths_to_check = (
        list(config_paths)
        if config_paths is not None
        else [
            Path.home() / ".gemini" / "config" / "plugins" / "brightspace-study-sync" / "config.json",
            Path.home() / ".brightspace-sync" / "profile.json",
            Path.home() / ".gemini" / "config" / "profile.json",
        ]
    )
    for cfg_path in paths_to_check:
        found = _read_email_from_json_config(Path(cfg_path))
        if found:
            return found

    git_email = _read_git_user_email()
    if git_email:
        return git_email

    return DEFAULT_POLITE_POOL_EMAIL


def _user_agent(email: str | None = None) -> str:
    contact = resolve_polite_pool_email(email)
    return f"BrightspaceStudySync/0.8.0 (mailto:{contact})"


def _http_get_json(
    url: str,
    *,
    timeout: int = 12,
    email: str | None = None,
) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": _user_agent(email)},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_download_bytes(
    url: str,
    *,
    timeout: int = 20,
    email: str | None = None,
    extra_headers: dict[str, str] | None = None,
    accept: str | None = None,
) -> bytes:
    headers = {
        "User-Agent": _user_agent(email),
        "Accept": (accept or "application/pdf,application/octet-stream;q=0.9,*/*;q=0.8"),
    }
    if extra_headers:
        for hdr_key, hdr_val in extra_headers.items():
            headers[hdr_key] = hdr_val
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def scaffold_workspace(output_dir: Path) -> dict[str, Path]:
    """Create standard research workspace directories under output_dir."""
    root = Path(output_dir)
    created: dict[str, Path] = {}
    for folder in WORKSPACE_FOLDERS:
        target = root / folder
        target.mkdir(parents=True, exist_ok=True)
        created[folder] = target
    return created


def map_folder_tier(folder_tier: str | None) -> str:
    """Map screened paper folder_tier to 01-Base-Papers or 02-Secondary-Sources."""
    normalized = str(folder_tier or "").strip().strip("/\\").lower()
    if normalized in _BASE_TIER_ALIASES:
        return "01-Base-Papers"
    if normalized in _SECONDARY_TIER_ALIASES:
        return "02-Secondary-Sources"
    return "02-Secondary-Sources"


def load_screened_papers(input_path: Path) -> list[dict[str, Any]]:
    """Load screened paper entries from JSON (list or dict with papers/entries/items)."""
    path = Path(input_path)
    if not path.is_file():
        raise FileNotFoundError(f"Screened papers file not found: {path}")

    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict):
        items = None
        for key in ("papers", "entries", "items"):
            if key in raw:
                items = raw[key]
                break
        if not isinstance(items, list):
            raise ValueError(
                "screened_papers.json dict must contain a 'papers', 'entries', or 'items' list"
            )
    else:
        raise ValueError("screened_papers.json must be a JSON list or object")

    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"Paper entry at index {idx} must be a JSON object")
        normalized.append(
            {
                "title": str(item.get("title") or "").strip(),
                "authors": item.get("authors"),
                "year": item.get("year"),
                "doi": str(item.get("doi") or "").strip(),
                "folder_tier": map_folder_tier(item.get("folder_tier")),
                "url": str(item.get("url") or "").strip(),
                "arxiv_id": str(item.get("arxiv_id") or "").strip(),
                "corresponding_email": str(item.get("corresponding_email") or "").strip(),
            }
        )
    return normalized


def check_gitignore_coverage(
    gitignore_path: Path,
    target: str = ".brightspace-sync/",
) -> bool:
    """Return True if .gitignore exists and covers .brightspace-sync/."""
    path = Path(gitignore_path)
    if not path.is_file():
        return False

    bare = target.strip("/").lower()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        cleaned = entry.lstrip("/").rstrip("/").lower()
        if cleaned == bare:
            return True
    return False


def validate_extensions_schema(
    data: Any,
) -> tuple[bool, list[str], list[dict[str, Any]]]:
    """Validate .brightspace-sync/extensions.json provider schema (v1 and v2)."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return False, ["extensions.json root must be a JSON object"], []

    if "schema_version" in data and data["schema_version"] is not None:
        sv = data["schema_version"]
        if isinstance(sv, bool) or not isinstance(sv, int) or sv not in (1, 2):
            errors.append("extensions.json schema_version must be 1 or 2")

    providers = data.get("providers")
    if not isinstance(providers, list):
        return False, ["extensions.json must contain a 'providers' list"], []

    valid_providers: list[dict[str, Any]] = []
    for idx, entry in enumerate(providers):
        prefix = f"providers[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue

        if "provider_id" in entry and entry["provider_id"] is not None:
            if not isinstance(entry["provider_id"], str) or not entry["provider_id"].strip():
                errors.append(f"{prefix}.provider_id must be a non-empty string")

        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{prefix}.name must be a non-empty string")

        ptype = entry.get("type")
        if not isinstance(ptype, str) or ptype.strip() not in VALID_PROVIDER_TYPES:
            allowed = ", ".join(sorted(VALID_PROVIDER_TYPES))
            errors.append(f"{prefix}.type must be one of: {allowed}")

        enabled = entry.get("enabled", True)
        if not isinstance(enabled, bool):
            errors.append(f"{prefix}.enabled must be a boolean")

        if "auth_type" in entry and entry["auth_type"] is not None:
            atype = entry["auth_type"]
            if not isinstance(atype, str) or atype.strip() not in VALID_AUTH_TYPES:
                allowed_auth = ", ".join(sorted(VALID_AUTH_TYPES))
                errors.append(f"{prefix}.auth_type must be one of: {allowed_auth}")

        if "doi_prefixes" in entry and entry["doi_prefixes"] is not None:
            prefixes = entry["doi_prefixes"]
            if not isinstance(prefixes, list):
                errors.append(f"{prefix}.doi_prefixes must be a list of strings")
            else:
                for p_idx, p_val in enumerate(prefixes):
                    if not isinstance(p_val, str) or not p_val.strip():
                        errors.append(
                            f"{prefix}.doi_prefixes[{p_idx}] must be a non-empty string"
                        )

        for url_key in ("url", "url_template", "endpoint", "endpoint_template"):
            if url_key in entry and entry[url_key] is not None:
                val = entry[url_key]
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"{prefix}.{url_key} must be a non-empty string")
                elif not val.strip().startswith(("http://", "https://", "file://")):
                    errors.append(
                        f"{prefix}.{url_key} must start with http://, https://, or file://"
                    )

        if "env_var_name" in entry and entry["env_var_name"] is not None:
            if not isinstance(entry["env_var_name"], str) or not entry["env_var_name"].strip():
                errors.append(f"{prefix}.env_var_name must be a non-empty string")

        if "optional_env_vars" in entry and entry["optional_env_vars"] is not None:
            opt_vars = entry["optional_env_vars"]
            if not isinstance(opt_vars, list):
                errors.append(f"{prefix}.optional_env_vars must be a list of strings")
            else:
                for v_idx, v_val in enumerate(opt_vars):
                    if not isinstance(v_val, str) or not v_val.strip():
                        errors.append(
                            f"{prefix}.optional_env_vars[{v_idx}] must be a non-empty string"
                        )

        if "header_map" in entry and entry["header_map"] is not None:
            hmap = entry["header_map"]
            if not isinstance(hmap, dict):
                errors.append(f"{prefix}.header_map must be an object")
            else:
                for hk, hv in hmap.items():
                    if not isinstance(hk, str) or not hk.strip():
                        errors.append(f"{prefix}.header_map keys must be non-empty strings")
                    if not isinstance(hv, str) or not hv.strip():
                        errors.append(
                            f"{prefix}.header_map[{hk!r}] must be a non-empty string"
                        )

        if "accept" in entry and entry["accept"] is not None:
            if not isinstance(entry["accept"], str) or not entry["accept"].strip():
                errors.append(f"{prefix}.accept must be a non-empty string")

        if "notes" in entry and entry["notes"] is not None:
            if not isinstance(entry["notes"], str):
                errors.append(f"{prefix}.notes must be a string")

        if "fallback_urls" in entry and entry["fallback_urls"] is not None:
            fb_urls = entry["fallback_urls"]
            if not isinstance(fb_urls, list):
                errors.append(f"{prefix}.fallback_urls must be a list of URL strings")
            else:
                for fb_idx, fb_val in enumerate(fb_urls):
                    if not isinstance(fb_val, str) or not fb_val.strip():
                        errors.append(
                            f"{prefix}.fallback_urls[{fb_idx}] must be a non-empty string"
                        )
                    elif not fb_val.strip().startswith(("http://", "https://", "file://")):
                        errors.append(
                            f"{prefix}.fallback_urls[{fb_idx}] must start with http://, https://, or file://"
                        )

        if "path" in entry and entry["path"] is not None:
            if not isinstance(entry["path"], str) or not entry["path"].strip():
                errors.append(f"{prefix}.path must be a non-empty string")

        valid_providers.append(entry)

    return len(errors) == 0, errors, valid_providers if not errors else []


def check_extensions(
    extensions_path: Path,
    gitignore_path: Path,
) -> dict[str, Any]:
    """Run pre-flight check for .brightspace-sync/extensions.json and .gitignore coverage."""
    ext_path = Path(extensions_path)
    gi_path = Path(gitignore_path)
    gitignore_covered = check_gitignore_coverage(gi_path)

    sci_chain_status = [
        {
            "name": src["name"],
            "url_template": src["url_template"],
            "placeholder": is_placeholder_url(src["url_template"]),
        }
        for src in SCI_SOURCE_CHAIN
    ]

    if not ext_path.is_file():
        return {
            "configured": False,
            "valid": True,
            "gitignore_covered": gitignore_covered,
            "providers": [],
            "sci_source_chain": sci_chain_status,
            "errors": [],
            "status_line": STATUS_NOT_CONFIGURED,
        }

    try:
        raw = json.loads(ext_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        err = f"Invalid JSON in {ext_path}: {exc}"
        return {
            "configured": True,
            "valid": False,
            "gitignore_covered": gitignore_covered,
            "providers": [],
            "errors": [err],
            "status_line": f"Local Retrieval Extensions: Invalid Configuration ({err})",
        }

    is_valid, errors, providers = validate_extensions_schema(raw)
    if not is_valid:
        joined = "; ".join(errors)
        return {
            "configured": True,
            "valid": False,
            "gitignore_covered": gitignore_covered,
            "providers": [],
            "errors": errors,
            "status_line": f"Local Retrieval Extensions: Invalid Configuration ({joined})",
        }

    enabled_names = [
        str(p["name"]).strip() for p in providers if p.get("enabled", True)
    ]
    if enabled_names:
        status_line = (
            f"Local Retrieval Extensions: Configured ({', '.join(enabled_names)})"
        )
        configured = True
    else:
        status_line = STATUS_NOT_CONFIGURED
        configured = False

    return {
        "configured": configured,
        "valid": True,
        "gitignore_covered": gitignore_covered,
        "providers": providers,
        "sci_source_chain": sci_chain_status,
        "errors": [],
        "status_line": status_line,
    }


def validate_downloaded_file(path: Path | str) -> tuple[bool, str]:
    """Gate 2 check: verify file exists, is non-empty, and starts with %PDF- magic bytes."""
    target = Path(path)
    if not target.is_file():
        return False, "file does not exist"

    size = target.stat().st_size
    if size == 0:
        return False, "empty file (0 bytes)"

    with target.open("rb") as handle:
        header = handle.read(512)

    if header.lstrip().startswith(b"%PDF-"):
        return True, "valid PDF header"

    lowered = header.lstrip().lower()
    if any(marker in lowered for marker in _HTML_MARKERS):
        return False, "HTML error page instead of PDF"

    return False, "non-PDF payload (missing %PDF- magic bytes)"


def _to_ascii(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return normalized.encode("ascii", "ignore").decode("ascii")


def sanitize_filename(name: str) -> str:
    """Remove filesystem-unsafe characters from a filename."""
    ascii_name = _to_ascii(name)
    cleaned = _UNSAFE_FILENAME_RE.sub("", ascii_name)
    cleaned = re.sub(r"\s+", "", cleaned).strip("._ ")
    return cleaned or "file"


def extract_first_author_surname(authors: Any) -> str:
    """Extract sanitized first-author surname from a string or list of author strings."""
    first = ""
    if isinstance(authors, list):
        for item in authors:
            if isinstance(item, str) and item.strip():
                first = item.strip()
                break
    elif isinstance(authors, str) and authors.strip():
        parts = re.split(r";|\s+and\s+|&", authors.strip(), maxsplit=1)
        first = parts[0].strip()

    if not first:
        return "Unknown"

    first = re.sub(r"\bet\s+al\.?$", "", first, flags=re.IGNORECASE).strip()
    if "," in first:
        surname = first.split(",", 1)[0].strip()
    else:
        tokens = first.split()
        surname = tokens[-1] if tokens else "Unknown"

    cleaned = re.sub(r"[^A-Za-z0-9-]+", "", _to_ascii(surname))
    return cleaned or "Unknown"


def extract_year_str(year: Any) -> str:
    """Extract 4-digit year string or return 'nd'."""
    if year is None:
        return "nd"
    match = _YEAR_RE.search(str(year))
    return match.group(1) if match else "nd"


def build_short_title(title: str, *, max_words: int = 4, max_chars: int = 36) -> str:
    """Build deterministic PascalCase ShortTitle from a paper title."""
    ascii_title = _to_ascii(title or "")
    words = re.findall(r"[A-Za-z0-9]+", ascii_title)
    if not words:
        return "Untitled"

    significant = [w for w in words if w.lower() not in _STOPWORDS]
    chosen = (significant or words)[:max_words]
    parts = [w[0].upper() + w[1:] for w in chosen if w]
    joined = "".join(parts)
    if len(joined) > max_chars:
        joined = joined[:max_chars]
    return sanitize_filename(joined) or "Untitled"


def build_paper_filename(paper: dict[str, Any]) -> str:
    """Build deterministic Author_Year_ShortTitle.pdf filename."""
    author = extract_first_author_surname(paper.get("authors"))
    year = extract_year_str(paper.get("year"))
    short_title = build_short_title(str(paper.get("title") or ""))
    stem = sanitize_filename(f"{author}_{year}_{short_title}")
    return f"{stem}.pdf"


def _resolve_unique_path(folder: Path, filename: str, reserved: set[Path]) -> Path:
    candidate = folder / filename
    if candidate not in reserved:
        reserved.add(candidate)
        return candidate

    stem = Path(filename).stem
    suffix = Path(filename).suffix or ".pdf"
    idx = 2
    while True:
        alt = folder / f"{stem}_{idx}{suffix}"
        if alt not in reserved:
            reserved.add(alt)
            return alt
        idx += 1


def _doi_matches_prefixes(doi: str, doi_prefixes: Any) -> bool:
    """Return True when doi_prefixes is omitted/wildcard or matches the paper DOI."""
    if not doi_prefixes:
        return True
    cleaned = [str(p).strip() for p in doi_prefixes if str(p).strip()]
    if not cleaned:
        return True
    if "*" in cleaned:
        return True
    clean_doi = doi.strip().lower()
    if not clean_doi:
        return False
    return any(clean_doi.startswith(p.lower()) for p in cleaned)


def _format_extension_template(
    tmpl: str,
    doi: str,
    title: str,
    email: str | None = None,
) -> str | None:
    if not tmpl:
        return None
    if "{doi}" in tmpl and not doi:
        return None
    try:
        return tmpl.format(
            doi=urllib.parse.quote(doi),
            title=urllib.parse.quote(title),
            email=urllib.parse.quote((email or "").strip()),
        )
    except (KeyError, ValueError, IndexError):
        return None


def _resolve_provider_headers(
    cand: dict[str, Any],
) -> tuple[dict[str, str] | None, str | None]:
    """Resolve env-var API headers for a candidate without exposing secret values."""
    auth_type = str(cand.get("auth_type") or "none").strip().lower()
    if auth_type != "api_key_header":
        return {}, None

    env_var_name = str(cand.get("env_var_name") or "").strip()
    env_values: dict[str, str] = {}
    if env_var_name:
        primary_val = os.environ.get(env_var_name, "").strip()
        if not primary_val:
            return None, f"skipped: missing required environment variable {env_var_name}"
        env_values[env_var_name] = primary_val

    for opt_var in cand.get("optional_env_vars") or []:
        opt_name = str(opt_var or "").strip()
        if opt_name:
            opt_val = os.environ.get(opt_name, "").strip()
            if opt_val:
                env_values[opt_name] = opt_val

    resolved_headers: dict[str, str] = {}
    header_map = cand.get("header_map") or {}
    if isinstance(header_map, dict):
        for hdr_name, hdr_tmpl in header_map.items():
            hdr_key = str(hdr_name or "").strip()
            tmpl_str = str(hdr_tmpl or "").strip()
            if not hdr_key or not tmpl_str:
                continue
            placeholders = re.findall(r"\{([A-Za-z0-9_]+)\}", tmpl_str)
            if any(ph not in env_values for ph in placeholders):
                continue
            resolved_val = tmpl_str
            for ph in placeholders:
                resolved_val = resolved_val.replace(f"{{{ph}}}", env_values[ph])
            if resolved_val:
                resolved_headers[hdr_key] = resolved_val

    return resolved_headers, None


def resolve_handoff_candidates(
    paper: dict[str, Any],
    *,
    extensions: list[dict[str, Any]] | None = None,
    email: str | None = None,
    include_placeholders: bool = False,
) -> list[dict[str, str]]:
    """Collect matching institutional_openurl and browser_handoff URLs for an unresolved paper."""
    doi = str(paper.get("doi") or "").strip()
    title = str(paper.get("title") or "").strip()
    handoffs: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for ext in extensions or []:
        if not ext.get("enabled", True):
            continue
        auth_type = str(ext.get("auth_type") or "none").strip().lower()
        if auth_type not in _HANDOFF_AUTH_TYPES:
            continue
        if not _doi_matches_prefixes(doi, ext.get("doi_prefixes")):
            continue

        ext_name = str(ext.get("name") or "extension")
        provider_id = str(ext.get("provider_id") or "")
        tmpl = str(
            ext.get("endpoint_template")
            or ext.get("url_template")
            or ext.get("endpoint")
            or ext.get("url")
            or ""
        ).strip()
        raw_templates = [tmpl] + [str(fb or "").strip() for fb in (ext.get("fallback_urls") or [])]
        for raw_tmpl in raw_templates:
            formatted = _format_extension_template(raw_tmpl, doi, title, email)
            if not formatted:
                continue
            if not include_placeholders and is_placeholder_url(formatted):
                continue
            if formatted not in seen_urls:
                seen_urls.add(formatted)
                handoffs.append(
                    {
                        "provider_id": provider_id,
                        "provider": ext_name,
                        "auth_type": auth_type,
                        "url": formatted,
                    }
                )
    return handoffs


def resolve_pdf_candidates(
    paper: dict[str, Any],
    *,
    email: str | None = None,
    offline: bool = False,
    extensions: list[dict[str, Any]] | None = None,
    sci_sources: list[dict[str, str]] | tuple[dict[str, str], ...] | None = None,
    include_placeholders: bool = False,
    timeout: int = 12,
    failure_reasons: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Collect ordered candidate PDF URLs from OA, arXiv, local extensions, and the Sci source chain."""
    candidates: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    def _add(
        provider: str,
        url: str,
        ext_meta: dict[str, Any] | None = None,
    ) -> None:
        clean = url.strip()
        if not clean:
            return
        if not include_placeholders and is_placeholder_url(clean):
            return
        if clean not in seen_urls:
            seen_urls.add(clean)
            entry: dict[str, Any] = {"provider": provider, "url": clean}
            if ext_meta:
                entry.update(ext_meta)
            candidates.append(entry)

    def _format_template(tmpl: str, doi_val: str, title_val: str) -> str | None:
        return _format_extension_template(tmpl, doi_val, title_val, email)

    direct_url = str(paper.get("url") or "").strip()
    if direct_url.startswith(("http://", "https://")):
        _add("direct_url", direct_url)

    arxiv_id = str(paper.get("arxiv_id") or "").strip()
    if arxiv_id:
        _add("arxiv", f"https://arxiv.org/pdf/{arxiv_id}.pdf")

    doi = str(paper.get("doi") or "").strip()
    title = str(paper.get("title") or "").strip()

    for ext in extensions or []:
        if not ext.get("enabled", True):
            continue
        auth_type = str(ext.get("auth_type") or "none").strip().lower()
        if auth_type in _HANDOFF_AUTH_TYPES:
            continue
        if not _doi_matches_prefixes(doi, ext.get("doi_prefixes")):
            continue

        ext_name = str(ext.get("name") or "extension")
        tmpl = str(
            ext.get("endpoint_template")
            or ext.get("url_template")
            or ext.get("endpoint")
            or ext.get("url")
            or ""
        ).strip()

        ext_meta: dict[str, Any] | None = None
        if auth_type == "api_key_header" or ext.get("accept") or ext.get("header_map"):
            ext_meta = {"auth_type": auth_type}
            if ext.get("env_var_name"):
                ext_meta["env_var_name"] = str(ext["env_var_name"]).strip()
            if ext.get("optional_env_vars"):
                ext_meta["optional_env_vars"] = [
                    str(v).strip() for v in ext["optional_env_vars"] if str(v).strip()
                ]
            if ext.get("header_map"):
                ext_meta["header_map"] = dict(ext["header_map"])
            if ext.get("accept"):
                ext_meta["accept"] = str(ext["accept"]).strip()

        formatted = _format_template(tmpl, doi, title)
        if formatted:
            _add(ext_name, formatted, ext_meta)
        for fb_idx, fb_raw in enumerate(ext.get("fallback_urls") or [], start=1):
            fb_formatted = _format_template(str(fb_raw or "").strip(), doi, title)
            if fb_formatted:
                _add(f"{ext_name}_fallback_{fb_idx}", fb_formatted, ext_meta)

    active_sci_sources = SCI_SOURCE_CHAIN if sci_sources is None else sci_sources

    active_email = resolve_polite_pool_email(email)
    if offline:
        for src in active_sci_sources:
            src_name = str(src.get("name") or "Sci-Source")
            src_tmpl = str(src.get("url_template") or src.get("url") or "").strip()
            src_formatted = _format_template(src_tmpl, doi, title)
            if src_formatted:
                _add(src_name, src_formatted)
        return candidates

    if doi:
        try:
            oa_url = (
                "https://api.openalex.org/works/"
                f"https://doi.org/{urllib.parse.quote(doi)}"
            )
            oa_data = _http_get_json(oa_url, timeout=timeout, email=email)
            best_oa = oa_data.get("best_oa_location") or {}
            oa_pdf = str(
                best_oa.get("pdf_url")
                or (oa_data.get("open_access") or {}).get("oa_url")
                or ""
            ).strip()
            if oa_pdf:
                _add("openalex_oa", oa_pdf)
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            ValueError,
        ) as exc:
            if failure_reasons is not None:
                failure_reasons.append(f"openalex_oa: {exc}")

    if doi and active_email:
        try:
            uw_url = (
                f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}"
                f"?email={urllib.parse.quote(active_email)}"
            )
            uw_data = _http_get_json(uw_url, timeout=timeout, email=active_email)
            best = uw_data.get("best_oa_location") or {}
            uw_pdf = str(best.get("url_for_pdf") or best.get("url") or "").strip()
            if uw_pdf:
                _add("unpaywall", uw_pdf)
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            ValueError,
        ) as exc:
            if failure_reasons is not None:
                failure_reasons.append(f"unpaywall: {exc}")

    for src in active_sci_sources:
        src_name = str(src.get("name") or "Sci-Source")
        src_tmpl = str(src.get("url_template") or src.get("url") or "").strip()
        src_formatted = _format_template(src_tmpl, doi, title)
        if src_formatted:
            _add(src_name, src_formatted)

    return candidates


def download_and_validate_pdf(
    url: str,
    dest_path: Path,
    *,
    timeout: int = 20,
    email: str | None = None,
    extra_headers: dict[str, str] | None = None,
    accept: str | None = None,
) -> tuple[bool, str]:
    """Download URL to a temporary .part file, validate with Gate 2, and move on success."""
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part_path = dest.with_suffix(dest.suffix + ".part")

    try:
        dl_kwargs: dict[str, Any] = {"timeout": timeout, "email": email}
        if extra_headers:
            dl_kwargs["extra_headers"] = extra_headers
        if accept:
            dl_kwargs["accept"] = accept
        payload = _http_download_bytes(url, **dl_kwargs)
        part_path.write_bytes(payload)
        valid, reason = validate_downloaded_file(part_path)
        if not valid:
            part_path.unlink(missing_ok=True)
            return False, reason
        part_path.replace(dest)
        return True, reason
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        part_path.unlink(missing_ok=True)
        return False, f"download error: {exc}"


def build_fallback_entry(
    paper: dict[str, Any],
    *,
    reason: str = "",
    handoff_links: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Generate Omni, ILL, and author-email fallback instructions for an unresolved paper."""
    title = str(paper.get("title") or "").strip()
    doi = str(paper.get("doi") or "").strip()
    year = extract_year_str(paper.get("year"))
    authors = paper.get("authors")
    if isinstance(authors, list):
        author_display = ", ".join(str(a).strip() for a in authors if str(a).strip())
    else:
        author_display = str(authors or "").strip()

    omni_query = doi or title
    scopus_boolean = f'DOI("{doi}")' if doi else f'TITLE("{title}")'
    ill_request = (
        f"Submit an Interlibrary Loan (Omni / ILL) request for "
        f"Title={title or 'Unknown'!r}, Year={year}, DOI={doi or '(verify DOI first)'}."
    )
    recipient = str(paper.get("corresponding_email") or "").strip() or "<corresponding-author-email>"
    author_email = (
        f"To: {recipient}\n"
        f"Subject: Request for accepted manuscript PDF: {title or doi}\n"
        f"Body: Hello Dr./Prof., I am reviewing \"{title or doi}\" ({year}) for a graduate "
        "literature review. Could you share an accepted manuscript PDF if institutional "
        "access is unavailable? Thank you."
    )

    return {
        "title": title,
        "authors": author_display or "Unknown",
        "year": year,
        "doi": doi,
        "folder_tier": map_folder_tier(paper.get("folder_tier")),
        "reason": reason or "no valid Open Access PDF retrieved",
        "omni_query": omni_query,
        "scopus_boolean": scopus_boolean,
        "interlibrary_loan": ill_request,
        "author_email_template": author_email,
        "handoff_links": list(handoff_links or []),
    }


def format_fallback_markdown(unresolved: list[dict[str, Any]]) -> str:
    """Format unresolved papers into a clean Omni/ILL/author-email fallback Markdown list."""
    if not unresolved:
        return "# Unresolved Papers Fallback List\n\nAll screened papers were resolved.\n"

    lines: list[str] = [
        "# Unresolved Papers Fallback List (Omni / ILL / Author Email)",
        "",
        "Retrieve these papers through Omni, "
        "Interlibrary Loan (ILL), or a polite author request.",
        "",
    ]
    for idx, item in enumerate(unresolved, start=1):
        lines.extend(
            [
                f"## {idx}. {item.get('title') or item.get('doi') or 'Untitled Paper'}",
                f"- Authors: {item.get('authors', 'Unknown')}",
                f"- Year: {item.get('year', 'nd')}",
                f"- DOI: {item.get('doi') or 'N/A'}",
                f"- Target Folder: {item.get('folder_tier', '02-Secondary-Sources')}",
                f"- Status Reason: {item.get('reason', 'unresolved')}",
                f"- Omni Search Query: `{item.get('omni_query', '')}`",
                f"- Scopus Boolean: `{item.get('scopus_boolean', '')}`",
                f"- ILL / Omni Get It: {item.get('interlibrary_loan', '')}",
            ]
        )
        handoff_links = item.get("handoff_links") or []
        if handoff_links:
            lines.append("- Institutional / Browser Handoff Links:")
            for link in handoff_links:
                lines.append(
                    f"  - [{link.get('provider', 'handoff')} ({link.get('auth_type', '')})]: {link.get('url', '')}"
                )
        lines.extend(
            [
                "- Author Email Draft:",
                "```text",
                str(item.get("author_email_template", "")),
                "```",
                "",
            ]
        )
    return "\n".join(lines)


def fetch_papers(
    input_path: Path,
    output_dir: Path,
    *,
    offline: bool = False,
    email: str | None = None,
    extensions_path: Path | None = None,
    gitignore_path: Path | None = None,
    fallback_out: Path | None = None,
    timeout: int = 15,
) -> dict[str, Any]:
    """Scaffold workspace, check extensions, fetch/validate PDFs, and emit fallback list."""
    out_root = Path(output_dir)
    folders = scaffold_workspace(out_root)
    resolved_email = resolve_polite_pool_email(email)

    ext_path = extensions_path or (out_root / ".brightspace-sync" / "extensions.json")
    gi_path = gitignore_path or (out_root / ".gitignore")
    ext_status = check_extensions(ext_path, gi_path)
    active_extensions = ext_status["providers"] if ext_status["valid"] else []

    papers = load_screened_papers(Path(input_path))
    reserved_paths: set[Path] = set()
    results: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    handoff_queue: list[dict[str, Any]] = []

    for paper in papers:
        tier = map_folder_tier(paper.get("folder_tier"))
        target_dir = folders[tier]
        filename = build_paper_filename(paper)
        dest_path = _resolve_unique_path(target_dir, filename, reserved_paths)

        if dest_path.is_file():
            valid_existing, existing_reason = validate_downloaded_file(dest_path)
            if valid_existing:
                results.append(
                    {
                        "title": paper["title"],
                        "doi": paper["doi"],
                        "status": "existing_valid",
                        "path": str(dest_path),
                        "provider": "local_cache",
                    }
                )
                continue

        failure_reasons: list[str] = []
        candidates = resolve_pdf_candidates(
            paper,
            email=resolved_email,
            offline=offline,
            extensions=active_extensions,
            timeout=timeout,
            failure_reasons=failure_reasons,
        )

        if offline:
            reason = "offline mode (live HTTP skipped)"
            handoff_links = resolve_handoff_candidates(
                paper, extensions=active_extensions, email=resolved_email
            )
            fb = build_fallback_entry(
                paper, reason=reason, handoff_links=handoff_links
            )
            unresolved.append(fb)
            if handoff_links:
                handoff_queue.append(
                    {
                        "title": paper["title"],
                        "doi": paper["doi"],
                        "folder_tier": tier,
                        "filename": dest_path.name,
                        "target_path": str(dest_path),
                        "handoff_urls": handoff_links,
                    }
                )
            results.append(
                {
                    "title": paper["title"],
                    "doi": paper["doi"],
                    "status": "unresolved",
                    "path": str(dest_path),
                    "reason": reason,
                }
            )
            continue

        downloaded = False
        for cand in candidates:
            extra_headers, skip_reason = _resolve_provider_headers(cand)
            if skip_reason is not None:
                failure_reasons.append(f"{cand['provider']}: {skip_reason}")
                continue
            ok, reason = download_and_validate_pdf(
                cand["url"],
                dest_path,
                timeout=timeout,
                email=resolved_email,
                extra_headers=extra_headers or None,
                accept=cand.get("accept") or None,
            )
            if ok:
                downloaded = True
                results.append(
                    {
                        "title": paper["title"],
                        "doi": paper["doi"],
                        "status": "downloaded",
                        "path": str(dest_path),
                        "provider": cand["provider"],
                        "url": cand["url"],
                    }
                )
                break
            failure_reasons.append(f"{cand['provider']}: {reason}")

        if not downloaded:
            reason = "; ".join(failure_reasons) if failure_reasons else "no Open Access PDF URL found"
            handoff_links = resolve_handoff_candidates(
                paper, extensions=active_extensions, email=resolved_email
            )
            fb = build_fallback_entry(
                paper, reason=reason, handoff_links=handoff_links
            )
            unresolved.append(fb)
            if handoff_links:
                handoff_queue.append(
                    {
                        "title": paper["title"],
                        "doi": paper["doi"],
                        "folder_tier": tier,
                        "filename": dest_path.name,
                        "target_path": str(dest_path),
                        "handoff_urls": handoff_links,
                    }
                )
            results.append(
                {
                    "title": paper["title"],
                    "doi": paper["doi"],
                    "status": "unresolved",
                    "path": str(dest_path),
                    "reason": reason,
                }
            )

    fallback_markdown = format_fallback_markdown(unresolved)
    fallback_path: Path | None = None
    if fallback_out is not None:
        fallback_path = Path(fallback_out)
    elif unresolved:
        fallback_path = folders["03-Discovery-Reports"] / "unresolved_papers.md"

    if fallback_path is not None:
        fallback_path.parent.mkdir(parents=True, exist_ok=True)
        fallback_path.write_text(fallback_markdown, encoding="utf-8")

    handoff_queue_path: Path | None = None
    if handoff_queue:
        handoff_queue_path = (
            folders["03-Discovery-Reports"] / "browser_handoff_queue.json"
        )
        handoff_queue_path.parent.mkdir(parents=True, exist_ok=True)
        handoff_queue_path.write_text(
            json.dumps(handoff_queue, indent=2), encoding="utf-8"
        )

    return {
        "output_dir": str(out_root),
        "extensions_status": ext_status,
        "total_papers": len(papers),
        "downloaded_count": sum(1 for r in results if r["status"] == "downloaded"),
        "existing_valid_count": sum(1 for r in results if r["status"] == "existing_valid"),
        "unresolved_count": len(unresolved),
        "results": results,
        "unresolved": unresolved,
        "fallback_markdown": fallback_markdown,
        "fallback_path": str(fallback_path) if fallback_path else None,
        "handoff_queue": handoff_queue,
        "handoff_queue_path": str(handoff_queue_path) if handoff_queue_path else None,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="BSS-013 Paper Fetcher: scaffold workspace, check retrieval extensions, and validate Gate 2 PDFs."
    )
    parser.add_argument(
        "--check-extensions",
        action="store_true",
        help="Run pre-flight check for .brightspace-sync/extensions.json and .gitignore coverage.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(".sync_staging/gemini_handoff/screened_papers.json"),
        help="Path to screened_papers.json.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Target workspace directory for 01-Base-Papers/, 02-Secondary-Sources/, 03-Discovery-Reports/, and drafts/.",
    )
    parser.add_argument(
        "--extensions-path",
        type=Path,
        default=Path(".brightspace-sync/extensions.json"),
        help="Path to extensions.json.",
    )
    parser.add_argument(
        "--gitignore-path",
        type=Path,
        default=Path(".gitignore"),
        help="Path to .gitignore.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip live HTTP downloads and generate Omni/ILL fallback list.",
    )
    parser.add_argument(
        "--email",
        type=str,
        default=None,
        help="Optional polite-pool email for OpenAlex/Unpaywall (auto-resolved if omitted).",
    )
    parser.add_argument(
        "--fallback-out",
        type=Path,
        default=None,
        help="Optional output path for the Omni/ILL/author-email fallback Markdown list.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON output to stdout.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.check_extensions:
        status = check_extensions(args.extensions_path, args.gitignore_path)
        if args.json:
            print(json.dumps(status, indent=2))
        else:
            print(status["status_line"])
            if not status["gitignore_covered"]:
                print("Warning: .brightspace-sync/ is not covered by .gitignore", file=sys.stderr)
        return 0 if status["valid"] else 1

    summary = fetch_papers(
        args.input,
        args.output_dir,
        offline=args.offline,
        email=args.email,
        extensions_path=args.extensions_path,
        gitignore_path=args.gitignore_path,
        fallback_out=args.fallback_out,
    )
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(summary["extensions_status"]["status_line"])
        print(
            f"Processed {summary['total_papers']} papers: "
            f"{summary['downloaded_count']} downloaded, "
            f"{summary['existing_valid_count']} existing valid, "
            f"{summary['unresolved_count']} unresolved."
        )
        if summary["unresolved"]:
            print(summary["fallback_markdown"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
