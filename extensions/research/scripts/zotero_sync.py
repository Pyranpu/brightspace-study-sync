#!/usr/bin/env python3
"""Local Zotero desktop API client, CSL-JSON offline fallback, and Word OpenXML citation emitter."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

DEFAULT_ZOTERO_ENDPOINT = "http://127.0.0.1:23119/api"
ALLOWED_HOST = "127.0.0.1"
ALLOWED_PORT = 23119
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_SPACE_ATTR = "{http://www.w3.org/XML/1998/namespace}space"
CSL_CITATION_SCHEMA = (
    "https://github.com/citation-style-language/schema/raw/master/csl-citation.json"
)

ET.register_namespace("w", W_NS)


def validate_endpoint(endpoint: str) -> str:
    """Validate and normalize the local Zotero API endpoint.

    Enforces http://127.0.0.1:23119/api and explicitly rejects localhost.
    """
    raw = (endpoint or "").strip()
    if not raw:
        raise ValueError(
            f"Zotero endpoint cannot be empty; expected {DEFAULT_ZOTERO_ENDPOINT}."
        )
    parsed = urllib.parse.urlparse(raw)
    hostname = (parsed.hostname or "").lower()
    if hostname == "localhost":
        raise ValueError(
            "Zotero endpoint must use 127.0.0.1:23119, never 'localhost'."
        )
    if parsed.scheme != "http" or hostname != ALLOWED_HOST or parsed.port != ALLOWED_PORT:
        raise ValueError(
            f"Invalid Zotero endpoint '{endpoint}'. Expected {DEFAULT_ZOTERO_ENDPOINT}."
        )
    path = parsed.path.rstrip("/")
    if path not in ("", "/api"):
        raise ValueError(
            f"Invalid Zotero API base path '{parsed.path}'. Expected '/api'."
        )
    return DEFAULT_ZOTERO_ENDPOINT


def _http_get_json(url: str, timeout: int = 5) -> Any:
    """Perform a local GET request and parse JSON response."""
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "Zotero-API-Version": "3",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = resp.read().decode("utf-8")
    return json.loads(payload)


def fetch_zotero_collections(
    *,
    endpoint: str = DEFAULT_ZOTERO_ENDPOINT,
    limit: int = 50,
    timeout: int = 5,
) -> list[dict[str, Any]]:
    """Fetch collections from the local Zotero desktop HTTP API."""
    base = validate_endpoint(endpoint)
    params = urllib.parse.urlencode({"limit": max(1, int(limit))})
    url = f"{base}/users/0/collections?{params}"
    data = _http_get_json(url, timeout=timeout)
    if not isinstance(data, list):
        return []
    return [entry for entry in data if isinstance(entry, dict)]


def fetch_zotero_items(
    query: str = "",
    *,
    collection_key: str = "",
    endpoint: str = DEFAULT_ZOTERO_ENDPOINT,
    limit: int = 25,
    timeout: int = 5,
) -> list[dict[str, Any]]:
    """Query items from the local Zotero desktop HTTP API."""
    base = validate_endpoint(endpoint)
    query_params: dict[str, Any] = {
        "limit": max(1, int(limit)),
        "format": "json",
    }
    if query.strip():
        query_params["q"] = query.strip()
        query_params["qmode"] = "titleCreatorYear"

    encoded = urllib.parse.urlencode(query_params)
    clean_col = collection_key.strip()
    if clean_col:
        path = f"/users/0/collections/{urllib.parse.quote(clean_col, safe='')}/items"
    else:
        path = "/users/0/items"
    url = f"{base}{path}?{encoded}"
    data = _http_get_json(url, timeout=timeout)
    if not isinstance(data, list):
        return []
    return [entry for entry in data if isinstance(entry, dict)]


def _extract_year(date_str: str) -> int | None:
    """Extract a 4-digit year from a date string if present."""
    for token in str(date_str or "").replace("-", " ").replace("/", " ").split():
        if len(token) == 4 and token.isdigit():
            return int(token)
    return None


def normalize_to_csl_item(raw_item: dict[str, Any]) -> dict[str, Any]:
    """Normalize either a Zotero API item or a CSL-JSON item into CSL-JSON format."""
    if "data" in raw_item and isinstance(raw_item["data"], dict):
        data = raw_item["data"]
        item_key = str(raw_item.get("key") or data.get("key") or "unknown")
        authors: list[dict[str, str]] = []
        for creator in data.get("creators") or []:
            if not isinstance(creator, dict):
                continue
            if creator.get("lastName"):
                authors.append(
                    {
                        "family": str(creator.get("lastName", "")).strip(),
                        "given": str(creator.get("firstName", "")).strip(),
                    }
                )
            elif creator.get("name"):
                authors.append({"literal": str(creator["name"]).strip()})

        year = _extract_year(str(data.get("date") or ""))
        csl: dict[str, Any] = {
            "id": item_key,
            "type": _map_zotero_type(str(data.get("itemType") or "article-journal")),
            "title": str(data.get("title") or "").strip(),
        }
        if authors:
            csl["author"] = authors
        if year is not None:
            csl["issued"] = {"date-parts": [[year]]}
        if data.get("DOI"):
            csl["DOI"] = str(data["DOI"]).strip()
        if data.get("publicationTitle"):
            csl["container-title"] = str(data["publicationTitle"]).strip()
        if data.get("url"):
            csl["URL"] = str(data["url"]).strip()
        return csl

    csl_out = dict(raw_item)
    if "id" not in csl_out:
        csl_out["id"] = str(csl_out.get("key") or "csl-item-1")
    if "type" not in csl_out:
        csl_out["type"] = "article-journal"
    return csl_out


def _map_zotero_type(zotero_type: str) -> str:
    """Map Zotero itemType values to CSL-JSON item types."""
    mapping = {
        "journalArticle": "article-journal",
        "conferencePaper": "paper-conference",
        "book": "book",
        "bookSection": "chapter",
        "report": "report",
        "thesis": "thesis",
        "webpage": "webpage",
    }
    return mapping.get(zotero_type, "article-journal")


def _matches_query(csl_item: dict[str, Any], query: str) -> bool:
    """Return True if a normalized CSL-JSON item matches a free-text query."""
    needle = query.strip().lower()
    if not needle:
        return True
    haystack_parts: list[str] = [
        str(csl_item.get("title") or ""),
        str(csl_item.get("DOI") or ""),
        str(csl_item.get("container-title") or ""),
        str(csl_item.get("id") or ""),
    ]
    for author in csl_item.get("author") or []:
        if isinstance(author, dict):
            haystack_parts.append(str(author.get("family") or ""))
            haystack_parts.append(str(author.get("given") or ""))
            haystack_parts.append(str(author.get("literal") or ""))
    issued = csl_item.get("issued")
    if isinstance(issued, dict):
        parts = issued.get("date-parts") or []
        if parts and isinstance(parts[0], list) and parts[0]:
            haystack_parts.append(str(parts[0][0]))
    haystack = " ".join(haystack_parts).lower()
    return all(token in haystack for token in needle.split())


def load_csl_json(
    csl_json_path: str | Path,
    *,
    query: str = "",
) -> list[dict[str, Any]]:
    """Load and optionally filter items from a local CSL-JSON drop file."""
    path = Path(csl_json_path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to read CSL-JSON file '{path}': {exc}") from exc
    if isinstance(raw, dict):
        raw_items = raw.get("items") or []
    elif isinstance(raw, list):
        raw_items = raw
    else:
        raw_items = []
    normalized = [
        normalize_to_csl_item(item) for item in raw_items if isinstance(item, dict)
    ]
    if query.strip():
        return [item for item in normalized if _matches_query(item, query)]
    return normalized


def query_items_with_fallback(
    query: str = "",
    *,
    collection_key: str = "",
    csl_json_path: str | Path | None = None,
    endpoint: str = DEFAULT_ZOTERO_ENDPOINT,
    limit: int = 25,
    timeout: int = 5,
) -> dict[str, Any]:
    """Query local Zotero desktop API and fall back to a CSL-JSON drop file if offline."""
    validated_endpoint = validate_endpoint(endpoint)
    try:
        raw_items = fetch_zotero_items(
            query=query,
            collection_key=collection_key,
            endpoint=validated_endpoint,
            limit=limit,
            timeout=timeout,
        )
        items = [normalize_to_csl_item(item) for item in raw_items]
        return {
            "source": "zotero_local_api",
            "offline": False,
            "endpoint": validated_endpoint,
            "count": len(items),
            "items": items,
        }
    except (urllib.error.URLError, OSError, TimeoutError, ValueError) as exc:
        err_msg = str(exc)
        if csl_json_path is not None:
            fallback_path = Path(csl_json_path)
            if fallback_path.exists():
                try:
                    items = load_csl_json(fallback_path, query=query)
                except ValueError as fb_exc:
                    return {
                        "source": "offline_unavailable",
                        "offline": True,
                        "endpoint": validated_endpoint,
                        "fallback_path": str(fallback_path),
                        "error": f"{err_msg}; fallback error: {fb_exc}",
                        "count": 0,
                        "items": [],
                    }
                return {
                    "source": "csl_json_fallback",
                    "offline": True,
                    "endpoint": validated_endpoint,
                    "fallback_path": str(fallback_path),
                    "error": err_msg,
                    "count": len(items),
                    "items": items,
                }
        return {
            "source": "offline_unavailable",
            "offline": True,
            "endpoint": validated_endpoint,
            "error": err_msg,
            "count": 0,
            "items": [],
        }


def format_inline_citation(items: list[dict[str, Any]]) -> str:
    """Build a compact author-year inline citation string from CSL-JSON items."""
    if not items:
        return "(Citation missing)"
    parts: list[str] = []
    for item in items:
        csl = normalize_to_csl_item(item)
        authors = csl.get("author") or []
        if not authors:
            author_label = str(csl.get("title") or csl.get("id") or "Unknown")[:24]
        elif len(authors) == 1:
            first = authors[0]
            author_label = str(first.get("family") or first.get("literal") or "Unknown")
        elif len(authors) == 2:
            a1 = str(authors[0].get("family") or authors[0].get("literal") or "Unknown")
            a2 = str(authors[1].get("family") or authors[1].get("literal") or "Unknown")
            author_label = f"{a1} & {a2}"
        else:
            first = authors[0]
            a1 = str(first.get("family") or first.get("literal") or "Unknown")
            author_label = f"{a1} et al."

        year_label = "n.d."
        issued = csl.get("issued")
        if isinstance(issued, dict):
            date_parts = issued.get("date-parts") or []
            if date_parts and isinstance(date_parts[0], list) and date_parts[0]:
                year_label = str(date_parts[0][0])
        parts.append(f"{author_label}, {year_label}")
    return f"({'; '.join(parts)})"


def build_zotero_csl_payload(
    items: list[dict[str, Any]],
    *,
    formatted_citation: str = "",
) -> dict[str, Any]:
    """Build the JSON payload embedded inside ADDIN ZOTERO_ITEM CSL_CITATION."""
    csl_items = [normalize_to_csl_item(item) for item in items]
    visible = formatted_citation.strip() or format_inline_citation(csl_items)
    digest_seed = "|".join(str(item.get("id") or "") for item in csl_items) + "|" + visible
    citation_id = hashlib.sha1(digest_seed.encode("utf-8")).hexdigest()[:10]

    citation_items = []
    for item in csl_items:
        item_id = str(item.get("id") or "unknown")
        citation_items.append(
            {
                "id": item_id,
                "uris": [f"http://zotero.org/users/local/0/items/{item_id}"],
                "itemData": item,
            }
        )

    return {
        "citationID": citation_id,
        "properties": {
            "formattedCitation": visible,
            "plainCitation": visible,
            "noteIndex": 0,
        },
        "citationItems": citation_items,
        "schema": CSL_CITATION_SCHEMA,
    }


def emit_word_citation_xml(
    items: list[dict[str, Any]],
    *,
    formatted_citation: str = "",
) -> str:
    """Emit a native Word OpenXML w:p element containing an ADDIN ZOTERO_ITEM CSL_CITATION field."""
    if not items:
        raise ValueError("At least one citation item is required to emit Word OpenXML.")

    payload = build_zotero_csl_payload(items, formatted_citation=formatted_citation)
    visible_text = payload["properties"]["formattedCitation"]
    instr_value = f" ADDIN ZOTERO_ITEM CSL_CITATION {json.dumps(payload, ensure_ascii=False)} "

    p_elem = ET.Element(f"{{{W_NS}}}p")

    r_begin = ET.SubElement(p_elem, f"{{{W_NS}}}r")
    fld_begin = ET.SubElement(r_begin, f"{{{W_NS}}}fldChar")
    fld_begin.set(f"{{{W_NS}}}fldCharType", "begin")

    r_instr = ET.SubElement(p_elem, f"{{{W_NS}}}r")
    instr_elem = ET.SubElement(r_instr, f"{{{W_NS}}}instrText")
    instr_elem.set(XML_SPACE_ATTR, "preserve")
    instr_elem.text = instr_value

    r_sep = ET.SubElement(p_elem, f"{{{W_NS}}}r")
    fld_sep = ET.SubElement(r_sep, f"{{{W_NS}}}fldChar")
    fld_sep.set(f"{{{W_NS}}}fldCharType", "separate")

    r_text = ET.SubElement(p_elem, f"{{{W_NS}}}r")
    t_elem = ET.SubElement(r_text, f"{{{W_NS}}}t")
    t_elem.set(XML_SPACE_ATTR, "preserve")
    t_elem.text = visible_text

    r_end = ET.SubElement(p_elem, f"{{{W_NS}}}r")
    fld_end = ET.SubElement(r_end, f"{{{W_NS}}}fldChar")
    fld_end.set(f"{{{W_NS}}}fldCharType", "end")

    return ET.tostring(p_elem, encoding="unicode")


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description=(
            "Query local Zotero desktop API (127.0.0.1:23119) with offline CSL-JSON "
            "fallback and emit native Word OpenXML citation fields."
        )
    )
    parser.add_argument(
        "--query",
        default="",
        help="Search query for Zotero items or CSL-JSON fallback.",
    )
    parser.add_argument(
        "--collection",
        default="",
        help="Optional Zotero collection key to scope the live API query.",
    )
    parser.add_argument(
        "--csl-json",
        default=None,
        help="Path to local CSL-JSON drop file used when Zotero desktop is offline.",
    )
    parser.add_argument(
        "--emit-xml",
        action="store_true",
        help="Emit native Word OpenXML ADDIN ZOTERO_ITEM CSL_CITATION paragraph XML.",
    )
    parser.add_argument(
        "--formatted-citation",
        default="",
        help="Optional override for the visible formatted citation text in emitted XML.",
    )
    parser.add_argument(
        "--endpoint",
        default=DEFAULT_ZOTERO_ENDPOINT,
        help=f"Local Zotero API endpoint (must be {DEFAULT_ZOTERO_ENDPOINT}).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        result = query_items_with_fallback(
            query=args.query,
            collection_key=args.collection,
            csl_json_path=args.csl_json,
            endpoint=args.endpoint,
        )
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 2

    if args.emit_xml:
        items = result.get("items") or []
        if not items:
            print(
                json.dumps(
                    {"error": "No matching citation items found to emit XML.", "result": result},
                    indent=2,
                ),
                file=sys.stderr,
            )
            return 1
        xml_out = emit_word_citation_xml(
            items,
            formatted_citation=args.formatted_citation,
        )
        print(xml_out)
        return 0

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
