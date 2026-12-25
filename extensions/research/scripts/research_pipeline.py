#!/usr/bin/env python3
"""Selective 3-tier Deep Research router and mandatory Retrieve Full-Text PDF cascade."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


def _find_repo_root(start: Path | None = None) -> Path:
    """Walk upward from this file to locate the BSS repo root (plugin.json + scripts/)."""
    here = (start or Path(__file__).resolve()).parent
    for candidate in (here, *here.parents):
        if (candidate / "plugin.json").is_file() and (candidate / "scripts").is_dir():
            return candidate
    return here.parent


REPO_ROOT = _find_repo_root()
CORE_SCRIPTS_DIR = REPO_ROOT / "scripts"
if CORE_SCRIPTS_DIR.is_dir() and str(CORE_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_SCRIPTS_DIR))

from strictness import DISCOVERY_QUARANTINE_CATEGORY  # noqa: E402

DEEP_RESEARCH_MODEL = "deep-research-preview-04-2026"
INTERACTIONS_API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEEP_RESEARCH_TIERS = ("tier_0_skip", "tier_1_consumer", "tier_2_api")

_DOI_RE = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)\b")
_ARXIV_RE = re.compile(r"\barXiv:\s*(\d{4}\.\d{4,5}(?:v\d+)?)\b", re.IGNORECASE)


def _slug(text: str, fallback: str = "report") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (cleaned or fallback)[:64].strip("-")


def _http_get_json(url: str, *, timeout: int = 12) -> dict[str, Any]:
    contact = "student@example.edu"
    try:
        from paper_fetch import resolve_polite_pool_email  # type: ignore[import-not-found]

        resolved = resolve_polite_pool_email()
        if resolved:
            contact = resolved
    except Exception:
        try:
            ext_scripts = Path(__file__).resolve().parent
            if str(ext_scripts) not in sys.path:
                sys.path.insert(0, str(ext_scripts))
            import paper_fetch  # type: ignore[import-not-found]

            resolved = paper_fetch.resolve_polite_pool_email()
            if resolved:
                contact = resolved
        except Exception:
            pass
    req = urllib.request.Request(
        url,
        headers={"User-Agent": f"BrightspaceStudySync/0.8.0 (mailto:{contact})"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_post_json(
    url: str,
    payload: dict[str, Any],
    *,
    headers: dict[str, str],
    timeout: int = 30,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_candidate_references(text: str) -> list[dict[str, Any]]:
    """Extract DOIs, arXiv IDs, and quoted/numbered bibliography lines from draft text."""
    refs: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    for line in (text or "").splitlines():
        clean = line.strip()
        if not clean:
            continue
        doi_m = _DOI_RE.search(clean)
        arxiv_m = _ARXIV_RE.search(clean)
        doi = doi_m.group(1).rstrip(".,;)") if doi_m else ""
        arxiv_id = arxiv_m.group(1) if arxiv_m else ""
        quoted_m = re.search(r'"([^"]{10,200})"', clean)
        is_bib_line = bool(re.match(r"^(?:\[\d+\]|\d+\.|-)\s+.{15,}", clean))

        if not (doi or arxiv_id or quoted_m or is_bib_line):
            continue

        title_guess = quoted_m.group(1).strip() if quoted_m else clean
        title_guess = re.sub(r"^(?:\[\d+\]|\d+\.|-)\s+", "", title_guess).strip()
        key = doi.lower() or arxiv_id.lower() or title_guess.lower()[:120]
        if key in seen_keys:
            continue
        seen_keys.add(key)
        refs.append(
            {
                "raw": clean,
                "doi": doi,
                "arxiv_id": arxiv_id,
                "title_guess": title_guess[:240],
            }
        )
    return refs


def verify_reference_crossref_openalex(
    ref: dict[str, Any],
    *,
    timeout: int = 12,
    offline: bool = False,
) -> dict[str, Any]:
    """Verify bibliographic existence against CrossRef and OpenAlex without crashing offline."""
    doi = str(ref.get("doi") or "").strip()
    title_guess = str(ref.get("title_guess") or ref.get("raw") or "").strip()
    if offline:
        return {
            "status": "offline_unverified",
            "source": "offline",
            "doi": doi,
            "title": title_guess,
            "year": None,
            "venue": "",
            "oa_pdf_url": "",
        }

    # Try CrossRef first
    try:
        if doi:
            cr_url = f"https://api.crossref.org/works/{urllib.parse.quote(doi)}"
            cr_data = _http_get_json(cr_url, timeout=timeout).get("message", {})
        else:
            cr_url = f"https://api.crossref.org/works?rows=1&query.title={urllib.parse.quote(title_guess)}"
            items = _http_get_json(cr_url, timeout=timeout).get("message", {}).get("items", [])
            cr_data = items[0] if items else {}

        if cr_data:
            matched_title = " ".join(cr_data.get("title") or []).strip()
            matched_doi = str(cr_data.get("DOI") or doi).strip()
            issued = cr_data.get("issued", {}).get("date-parts", [[None]])
            year = issued[0][0] if issued and issued[0] else None
            venue = " ".join(cr_data.get("container-title") or []).strip()
            status = "ok"
            if doi and matched_doi.lower() != doi.lower():
                status = "major_mismatch"
            elif title_guess and matched_title:
                t_words = set(re.findall(r"[a-z0-9]{4,}", title_guess.lower()))
                m_words = set(re.findall(r"[a-z0-9]{4,}", matched_title.lower()))
                overlap = len(t_words & m_words)
                if t_words and overlap == 0:
                    status = "major_mismatch"
                elif t_words and overlap < max(1, len(t_words) // 2):
                    status = "minor_mismatch"
            return {
                "status": status,
                "source": "crossref",
                "doi": matched_doi,
                "title": matched_title or title_guess,
                "year": year,
                "venue": venue,
                "oa_pdf_url": "",
            }
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        pass

    # Fallback to OpenAlex
    try:
        if doi:
            oa_url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi)}"
            oa_data = _http_get_json(oa_url, timeout=timeout)
        else:
            oa_url = f"https://api.openalex.org/works?per-page=1&search={urllib.parse.quote(title_guess)}"
            results = _http_get_json(oa_url, timeout=timeout).get("results", [])
            oa_data = results[0] if results else {}

        if oa_data:
            matched_doi = str(oa_data.get("doi") or "").replace("https://doi.org/", "").strip()
            matched_title = str(oa_data.get("title") or "").strip()
            best_oa = oa_data.get("best_oa_location") or {}
            pdf_url = str(best_oa.get("pdf_url") or oa_data.get("open_access", {}).get("oa_url") or "")
            return {
                "status": "ok" if (matched_title or matched_doi) else "major_mismatch",
                "source": "openalex",
                "doi": matched_doi or doi,
                "title": matched_title or title_guess,
                "year": oa_data.get("publication_year"),
                "venue": str((best_oa.get("source") or {}).get("display_name") or ""),
                "oa_pdf_url": pdf_url,
            }
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        pass

    return {
        "status": "offline_unverified",
        "source": "unavailable",
        "doi": doi,
        "title": title_guess,
        "year": None,
        "venue": "",
        "oa_pdf_url": "",
    }


def _build_institutional_guidance(ref: dict[str, Any], verified: dict[str, Any]) -> dict[str, Any]:
    doi = str(verified.get("doi") or ref.get("doi") or "").strip()
    title = str(verified.get("title") or ref.get("title_guess") or "").strip()
    query_core = f'"{title}"' if title else doi

    return {
        "omni_query": doi or title,
        "scopus_boolean": f'DOI("{doi}")' if doi else f'TITLE({query_core})',
        "ieee_xplore_ezproxy": (
            f"Search IEEE Xplore via university EZproxy using DOI `{doi}`"
            if doi
            else f"Search IEEE Xplore via university EZproxy for `{title}`"
        ),
        "dimensions_oa_query": doi or title,
        "interlibrary_loan": (
            f"Submit an Interlibrary Loan (ILL / Omni Get It) request with Title={title!r} and DOI={doi or '(verify DOI first)'}."
        ),
        "author_email_template": (
            f"Hello Dr./Prof., I am reading your paper \"{title or doi}\" for a graduate literature review. "
            "Could you share an accepted manuscript PDF if institutional access is unavailable? Thank you."
        ),
        "zotero_workflow": (
            "Add to Zotero via Zotero Connector or DOI lookup, run zotero-format-metadata and ZoteroCiteLinker, "
            "and place the verified PDF in sources/01-Base-Papers/ or sources/02-Secondary-Sources/."
        ),
    }


def cascade_open_access_retrieval(
    ref: dict[str, Any],
    *,
    verified: dict[str, Any] | None = None,
    email: str | None = None,
    offline: bool = False,
    timeout: int = 12,
) -> dict[str, Any]:
    """Cascade OA sources (OpenAlex OA -> Unpaywall polite pool -> arXiv) and halt cleanly on paywalls."""
    ver = verified or verify_reference_crossref_openalex(ref, timeout=timeout, offline=offline)
    doi = str(ver.get("doi") or ref.get("doi") or "").strip()
    arxiv_id = str(ref.get("arxiv_id") or "").strip()
    guidance = _build_institutional_guidance(ref, ver)

    if ver.get("oa_pdf_url"):
        return {
            "resolved": True,
            "provider": "openalex_oa",
            "pdf_url": ver["oa_pdf_url"],
            "paywalled": False,
            "verified": ver,
            "institutional_guidance": guidance,
        }

    if not offline and doi and email:
        try:
            uw_url = (
                f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}"
                f"?email={urllib.parse.quote(email.strip())}"
            )
            uw = _http_get_json(uw_url, timeout=timeout)
            best = uw.get("best_oa_location") or {}
            pdf_url = str(best.get("url_for_pdf") or best.get("url") or "").strip()
            if pdf_url:
                return {
                    "resolved": True,
                    "provider": "unpaywall",
                    "pdf_url": pdf_url,
                    "paywalled": False,
                    "verified": ver,
                    "institutional_guidance": guidance,
                }
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
            pass

    if arxiv_id:
        return {
            "resolved": True,
            "provider": "arxiv",
            "pdf_url": f"https://arxiv.org/pdf/{arxiv_id}.pdf",
            "paywalled": False,
            "verified": ver,
            "institutional_guidance": guidance,
        }

    return {
        "resolved": False,
        "provider": None,
        "pdf_url": "",
        "paywalled": True,
        "verified": ver,
        "institutional_guidance": guidance,
    }


def build_retrieve_plan(
    course_dir: Path,
    input_text_or_path: str,
    *,
    offline: bool = False,
    email: str | None = None,
) -> dict[str, Any]:
    """Generate a structured Retrieve Full-Text PDF verification and acquisition plan."""
    cdir = Path(course_dir)
    candidate_path = Path(input_text_or_path)
    if candidate_path.is_file():
        text = candidate_path.read_text(encoding="utf-8", errors="replace")
    else:
        text = input_text_or_path

    refs = extract_candidate_references(text)
    entries: list[dict[str, Any]] = []
    for ref in refs:
        ver = verify_reference_crossref_openalex(ref, offline=offline)
        cascade = cascade_open_access_retrieval(
            ref, verified=ver, email=email, offline=offline
        )
        entries.append(
            {
                "raw": ref["raw"],
                "verification": ver,
                "retrieval": cascade,
                "target_dirs": [
                    str(cdir / "sources" / "01-Base-Papers"),
                    str(cdir / "sources" / "02-Secondary-Sources"),
                ],
            }
        )

    return {
        "course_dir": str(cdir),
        "reference_count": len(entries),
        "oa_resolved_count": sum(1 for e in entries if e["retrieval"]["resolved"]),
        "paywalled_or_manual_count": sum(1 for e in entries if not e["retrieval"]["resolved"]),
        "entries": entries,
    }


def _extract_interactions_report(data: dict[str, Any]) -> tuple[list[str], str]:
    steps: list[str] = []
    for step in data.get("steps") or []:
        if isinstance(step, dict):
            summary = str(step.get("title") or step.get("summary") or step.get("status") or "").strip()
            if summary:
                steps.append(summary)
        elif isinstance(step, str) and step.strip():
            steps.append(step.strip())

    report_parts: list[str] = []
    outputs = data.get("outputs") or data.get("output") or []
    if isinstance(outputs, dict):
        outputs = [outputs]
    for item in outputs:
        if isinstance(item, dict):
            txt = item.get("text") or item.get("content") or ""
            if isinstance(txt, str) and txt.strip():
                report_parts.append(txt.strip())
    if not report_parts and isinstance(data.get("text"), str):
        report_parts.append(data["text"].strip())
    return steps, "\n\n".join(report_parts).strip()


def run_deep_research(
    course_dir: Path,
    topic: str,
    *,
    tier: str = "tier_1_consumer",
    confirm_paid_api: bool = False,
    api_key: str | None = None,
    poll_timeout: int = 180,
) -> dict[str, Any]:
    """Route discovery selectively through Tier 0, Tier 1 Consumer, or opt-in Tier 2 Interactions API."""
    if tier not in DEEP_RESEARCH_TIERS:
        raise ValueError(f"Invalid Deep Research tier {tier!r}. Expected: {DEEP_RESEARCH_TIERS}")

    cdir = Path(course_dir)
    quarantine_rel = f"sources/{DISCOVERY_QUARANTINE_CATEGORY}"

    if tier == "tier_0_skip":
        return {
            "tier": tier,
            "executed_paid_api": False,
            "quarantine_dir": quarantine_rel,
            "plan": (
                f"Skip Deep Research for '{topic}'. Run Scopus Boolean queries with multi-sort "
                "expanded-abstract screening, look up holdings in Omni/IEEE Xplore, and curate full-text PDFs in Zotero."
            ),
        }

    consumer_prompt = (
        f"Map candidate peer-reviewed terms, seminal authors, and subfields for: {topic}. "
        "Return structured search keywords and bibliographic candidates with DOIs where known. "
        "Treat this output strictly as quarantined topic discovery (Wikipedia Rule); do not treat summaries as primary evidence."
    )

    if tier == "tier_1_consumer":
        return {
            "tier": tier,
            "executed_paid_api": False,
            "quarantine_dir": quarantine_rel,
            "consumer_prompt": consumer_prompt,
            "note": (
                "Save any exported discovery report into sources/03-Discovery-Reports/ with "
                "is_discovery_quarantined=True and keep it disabled for Level 3 deliverables."
            ),
        }

    # Tier 2: Interactions API (dry-run preview unless explicit --confirm-paid-api + env key)
    effective_key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    request_payload = {
        "agent": DEEP_RESEARCH_MODEL,
        "input": consumer_prompt,
        "background": True,
        "collaborative_planning": True,
    }
    if not confirm_paid_api:
        return {
            "tier": tier,
            "dry_run": True,
            "executed_paid_api": False,
            "endpoint": INTERACTIONS_API_URL,
            "model": DEEP_RESEARCH_MODEL,
            "request_payload": request_payload,
            "quarantine_dir": quarantine_rel,
            "requires": "Pass --confirm-paid-api and set GEMINI_API_KEY in environment (never written to disk).",
        }
    if not effective_key:
        raise ValueError(
            "GEMINI_API_KEY environment variable is required for tier_2_api execution. Never write API keys to disk."
        )

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": effective_key,
    }
    created = _http_post_json(INTERACTIONS_API_URL, request_payload, headers=headers, timeout=30)
    interaction_id = str(created.get("id") or created.get("name") or "").strip()
    status = str(created.get("status") or "completed").lower()
    latest = created
    deadline = time.monotonic() + max(1, poll_timeout)

    while interaction_id and status in {"queued", "in_progress", "running"} and time.monotonic() < deadline:
        poll_url = f"{INTERACTIONS_API_URL}/{urllib.parse.quote(interaction_id)}"
        poll_req = urllib.request.Request(poll_url, headers={"x-goog-api-key": effective_key})
        with urllib.request.urlopen(poll_req, timeout=20) as resp:
            latest = json.loads(resp.read().decode("utf-8"))
        status = str(latest.get("status") or "").lower()
        if status in {"completed", "failed", "cancelled"}:
            break
        time.sleep(2)

    steps, report_body = _extract_interactions_report(latest)
    if not report_body:
        report_body = json.dumps(latest, indent=2)

    quarantine_dir = cdir / "sources" / DISCOVERY_QUARANTINE_CATEGORY
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    fname = f"DR_{_slug(topic)}.md"
    out_file = quarantine_dir / fname
    md_lines = [
        f"# Discovery Report (Quarantined): {topic}",
        "",
        f"Model: `{DEEP_RESEARCH_MODEL}`",
        "Status: Quarantined topic discovery (excluded from Level 3 refereed quotas).",
        "",
    ]
    if steps:
        md_lines.extend(["## Collaborative Planning Steps", *[f"- {s}" for s in steps], ""])
    md_lines.extend(["## Report", "", report_body, ""])
    out_file.write_text("\n".join(md_lines), encoding="utf-8", newline="\n")

    manifest_path = cdir / "manifest.json"
    rel_path = f"sources/{DISCOVERY_QUARANTINE_CATEGORY}/{fname}"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        items = manifest.setdefault("items", {})
        tid = f"discovery-{_slug(topic)}"
        items[tid] = {
            "topic_id": tid,
            "module_path": DISCOVERY_QUARANTINE_CATEGORY,
            "title": f"Discovery Report: {topic}",
            "type_identifier": "DiscoveryReport",
            "status": "downloaded",
            "category": DISCOVERY_QUARANTINE_CATEGORY,
            "original_filename": fname,
            "local_path": rel_path,
            "locked": False,
            "active_for_query": False,
            "is_primary_source": False,
            "is_discovery_quarantined": True,
            "notes": "Quarantined AI discovery report; retrieve full-text PDFs before citing.",
        }
        from course_sync import save_json_atomic
        save_json_atomic(manifest_path, manifest)

    return {
        "tier": tier,
        "dry_run": False,
        "executed_paid_api": True,
        "interaction_id": interaction_id,
        "status": status,
        "steps_count": len(steps),
        "saved_path": str(out_file),
        "local_path": rel_path,
        "active_for_query": False,
        "is_discovery_quarantined": True,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for research_pipeline."""
    parser = argparse.ArgumentParser(
        description=(
            "Selective 3-tier Deep Research router (with quarantine) and "
            "Open Access full-text retrieval planner."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ret = sub.add_parser(
        "retrieve-plan",
        help="Verify candidate references and build an Open Access / Omni retrieval plan.",
    )
    p_ret.add_argument("--course-dir", type=Path, required=True, help="Target course workspace directory.")
    p_ret.add_argument("--input", required=True, help="Path to draft/bibliography file or raw reference text.")
    p_ret.add_argument("--offline", action="store_true", help="Skip live CrossRef/OpenAlex/Unpaywall calls.")
    p_ret.add_argument("--email", default=None, help="Optional polite-pool email for Unpaywall.")
    p_ret.add_argument("--json", action="store_true", help="Emit JSON output (default).")

    p_dr = sub.add_parser(
        "deep-research",
        help="Route a topic through Tier 0, Tier 1 Consumer prompt, or dry-run/opt-in Tier 2 API.",
    )
    p_dr.add_argument("--course-dir", type=Path, required=True, help="Target course workspace directory.")
    p_dr.add_argument("--topic", required=True, help="Research topic to scope.")
    p_dr.add_argument(
        "--tier",
        choices=DEEP_RESEARCH_TIERS,
        default="tier_1_consumer",
        help="Deep Research routing tier (default: tier_1_consumer).",
    )
    p_dr.add_argument(
        "--confirm-paid-api",
        action="store_true",
        help="Required to execute paid Tier 2 API calls (reads GEMINI_API_KEY from env only).",
    )
    p_dr.add_argument(
        "--poll-timeout",
        type=int,
        default=180,
        help="Max seconds to poll a background Tier 2 interaction.",
    )
    p_dr.add_argument("--json", action="store_true", help="Emit JSON output (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "retrieve-plan":
            result = build_retrieve_plan(
                args.course_dir,
                args.input,
                offline=args.offline,
                email=args.email,
            )
        elif args.command == "deep-research":
            result = run_deep_research(
                args.course_dir,
                args.topic,
                tier=args.tier,
                confirm_paid_api=args.confirm_paid_api,
                poll_timeout=args.poll_timeout,
            )
        else:
            parser.error(f"Unknown command: {args.command}")
            return 2
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
