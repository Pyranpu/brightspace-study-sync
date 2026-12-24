"""Pure-stdlib transparent writing style linter and voice-card loader.

Checks Markdown or LaTeX study drafts for common AI-writing tells (em/en-dash
clause separators, banned buzzwords, contrasting formula templates, and overly
uniform sentence lengths), optionally merges a gitignored personal or
per-course voice_card.md, and builds a quote-locked Style-Fix prompt.

Python 3.10+ standard library only.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

EM_DASH = "\u2014"
EN_DASH = "\u2013"

DEFAULT_BANNED_PHRASES: tuple[str, ...] = (
    "delve",
    "delving",
    "tapestry",
    "testament",
    "holistic",
    "synergistic",
    "pivotal",
    "paramount",
    "multifaceted",
    "nuanced",
    "realm",
    "utilize",
    "leverage",
    "in conclusion",
    "it is important to note",
    "it is worth noting",
    "it's worth noting",
    "underscores the importance",
    "serves as a testament",
    "in today's fast-paced",
)

CONTRAST_TEMPLATE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "contrast_not_just",
        re.compile(r"\bnot\s+(?:just|only|merely)\b[^.!?\n]{2,80}\bbut\s+(?:also\s+)?\b", re.IGNORECASE),
    ),
    (
        "contrast_its_not",
        re.compile(r"\bit(?:'s| is)\s+not\s+about\b[^.!?\n]{2,70}\bit(?:'s| is)\s+about\b", re.IGNORECASE),
    ),
)

_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_DISPLAY_MATH_RE = re.compile(r"\$\$.*?\$\$", re.DOTALL)
_INLINE_MATH_RE = re.compile(r"\$[^$\n]+\$")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_NUMERIC_EN_DASH_RE = re.compile(rf"(?<=\d)\s*{EN_DASH}\s*(?=\d)")
_SPACED_EN_DASH_RE = re.compile(rf"\s+{EN_DASH}\s+")
_SPACED_EM_DASH_RE = re.compile(rf"\s*{EM_DASH}\s*")


def fix_dashes(text: str) -> tuple[str, int]:
    """Replace em-dash and spaced en-dash clause breaks while keeping numeric ranges."""
    if not text:
        return "", 0

    placeholders: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        token = f"__BSS_NUM_RANGE_{len(placeholders)}__"
        placeholders.append(f"{EN_DASH}")
        return token

    protected = re.sub(rf"(?<=\d){EN_DASH}(?=\d)", _stash, text)
    count = 0

    def _replace_clause(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return ", "

    updated = _SPACED_EM_DASH_RE.sub(_replace_clause, protected)
    updated = _SPACED_EN_DASH_RE.sub(_replace_clause, updated)
    # Catch any remaining non-numeric en-dashes not surrounded by spaces
    def _replace_tight_en(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return "-"

    updated = re.sub(rf"{EN_DASH}", _replace_tight_en, updated)

    for idx, original in enumerate(placeholders):
        updated = updated.replace(f"__BSS_NUM_RANGE_{idx}__", original)

    return updated, count


def _parse_voice_card_text(raw: str) -> dict[str, Any]:
    """Parse lightweight Markdown rules from a voice_card.md file."""
    banned: list[str] = []
    preferred: list[str] = []
    rules: list[str] = []
    max_sentence_words = 32
    section = ""

    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            heading = line.lstrip("#").strip().lower()
            if any(k in heading for k in ("ban", "avoid", "never", "forbidden")):
                section = "banned"
            elif any(k in heading for k in ("prefer", "use instead", "voice", "tone", "rule")):
                section = "preferred"
            else:
                section = "other"
            continue

        max_match = re.search(r"max[_\s-]*sentence[_\s-]*words\s*[:=]\s*(\d+)", line, re.IGNORECASE)
        if max_match:
            val = int(max_match.group(1))
            if 10 <= val <= 80:
                max_sentence_words = val
            continue

        item = re.sub(r"^[-*+]\s+", "", line).strip()
        if not item:
            continue

        if section == "banned":
            # Support comma-separated lists or single bullet phrases
            parts = [p.strip(" `\"'") for p in item.split(",") if p.strip(" `\"'")]
            for part in parts:
                if 2 <= len(part) <= 60:
                    banned.append(part.lower())
        elif section == "preferred":
            preferred.append(item[:140])
            rules.append(item[:140])
        elif len(rules) < 5:
            rules.append(item[:140])

    dedup_banned = list(dict.fromkeys(banned))
    summary_parts: list[str] = []
    if dedup_banned:
        summary_parts.append(f"Avoid: {', '.join(dedup_banned[:6])}")
    if preferred:
        summary_parts.append(f"Tone: {preferred[0]}")
    summary_parts.append(f"Target <= {max_sentence_words} words/sentence")

    return {
        "banned_phrases": dedup_banned,
        "preferred_rules": preferred[:8],
        "summary": "; ".join(summary_parts)[:240],
        "max_sentence_words": max_sentence_words,
    }


def resolve_voice_card(
    course_dir: str | Path | None = None,
    voice_card_path: str | Path | None = None,
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """Locate the highest-precedence personal/course voice_card.md if present."""
    candidates: list[tuple[str, Path]] = []
    if voice_card_path:
        candidates.append(("explicit", Path(voice_card_path).expanduser()))
    if course_dir:
        cpath = Path(course_dir).expanduser()
        candidates.append(("course", cpath / "style-guides" / "voice_card.md"))
    root = Path(repo_root).expanduser() if repo_root else Path(__file__).resolve().parent.parent
    candidates.append(("global", root / ".brightspace-sync" / "voice_card.md"))
    candidates.append(("global", Path.home() / ".brightspace-study-sync" / "voice_card.md"))

    for scope, candidate in candidates:
        try:
            if candidate.is_file():
                parsed = _parse_voice_card_text(candidate.read_text(encoding="utf-8", errors="replace"))
                return {
                    "active": True,
                    "scope": scope,
                    "path": str(candidate.resolve()),
                    **parsed,
                }
        except OSError:
            continue

    return {
        "active": False,
        "scope": "default",
        "path": "",
        "banned_phrases": [],
        "preferred_rules": [],
        "summary": "School-neutral default style (zero em/en-dash clause breaks, direct academic prose)",
        "max_sentence_words": 32,
    }


def voice_card_summary(course_dir: str | Path | None = None, repo_root: str | Path | None = None) -> dict[str, Any]:
    """Compact state payload describing the active voice card for Study Panel state."""
    vc = resolve_voice_card(course_dir=course_dir, repo_root=repo_root)
    return {
        "active": bool(vc["active"]),
        "scope": str(vc["scope"]),
        "summary": str(vc["summary"]),
        "custom_banned_count": len(vc["banned_phrases"]),
    }


def _strip_non_prose_for_sentences(text: str) -> str:
    cleaned = _FENCE_RE.sub("\n", text)
    cleaned = _DISPLAY_MATH_RE.sub(" ", cleaned)
    cleaned = _INLINE_MATH_RE.sub(" ", cleaned)
    cleaned = _INLINE_CODE_RE.sub(" ", cleaned)
    cleaned = _LINK_RE.sub(r"\1", cleaned)
    prose_lines: list[str] = []
    for line in cleaned.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#") or s.startswith("|") or s.startswith(">") or s.startswith("\\"):
            continue
        if re.match(r"^[-*_]{3,}$", s):
            continue
        s = re.sub(r"^[-*+]\s+", "", s)
        s = re.sub(r"^\d+\.\s+", "", s)
        prose_lines.append(s)
    return " ".join(prose_lines)


def _split_sentences(prose: str) -> list[str]:
    if not prose.strip():
        return []
    raw_parts = re.split(r"(?<=[.!?])\s+", prose.strip())
    sentences: list[str] = []
    for part in raw_parts:
        words = re.findall(r"[A-Za-z0-9'-]+", part)
        if len(words) >= 4:
            sentences.append(part.strip())
    return sentences


def build_style_fix_prompt(
    findings: list[dict[str, Any]],
    voice_card: dict[str, Any],
    source_name: str = "draft",
) -> str:
    """Build a quote-locked Style-Fix prompt targeting only flagged lines."""
    if not findings:
        return ""
    lines = [
        f"Revise ONLY the flagged prose lines in {source_name} to match my writing style.",
        "Hard Locks: preserve all citations, slide/page references, numbers, equations, headings, tables, and unflagged sentences verbatim.",
    ]
    if voice_card.get("active") and voice_card.get("summary"):
        lines.append(f"Active Voice Card ({voice_card.get('scope')}): {voice_card['summary']}.")
    else:
        lines.append("Active Style: school-neutral direct academic prose with zero em/en-dash clause breaks and no AI buzzwords.")
    lines.append("Flagged items to fix:")
    for idx, f in enumerate(findings[:10], start=1):
        loc = f"Line {f['line']}" if f.get("line") else "Document"
        quote = str(f.get("quote") or "").strip()
        quote_part = f' | Quote: "{quote}"' if quote else ""
        lines.append(f"{idx}. [{loc}] {f['rule']}: {f['suggestion']}{quote_part}")
    return "\n".join(lines)


def lint_style(
    text: str,
    voice_card_path: str | Path | None = None,
    course_dir: str | Path | None = None,
    source_name: str = "draft",
) -> dict[str, Any]:
    """Run transparent pure-stdlib style checks and return score, findings, and fix prompt."""
    vc = resolve_voice_card(course_dir=course_dir, voice_card_path=voice_card_path)
    all_banned = list(dict.fromkeys([*DEFAULT_BANNED_PHRASES, *vc["banned_phrases"]]))
    banned_patterns = [
        (phrase, re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE))
        for phrase in all_banned
    ]

    findings: list[dict[str, Any]] = []
    in_fence = False
    dash_count = 0
    banned_count = 0
    template_count = 0

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped or stripped.startswith("|"):
            continue

        # Remove inline code and math from the line before checking prose patterns
        check_line = _INLINE_CODE_RE.sub("", _INLINE_MATH_RE.sub("", raw_line))
        # Check em-dashes and non-numeric en-dashes
        non_num_line = _NUMERIC_EN_DASH_RE.sub(" ", check_line)
        if EM_DASH in non_num_line or EN_DASH in non_num_line:
            dash_count += non_num_line.count(EM_DASH) + non_num_line.count(EN_DASH)
            findings.append({
                "rule": "dash_clause_break",
                "severity": "medium",
                "line": lineno,
                "match": EM_DASH if EM_DASH in non_num_line else EN_DASH,
                "suggestion": "Replace em/en-dash clause separator with a comma, period, or parentheses.",
                "quote": stripped[:140],
            })

        # Check banned AI phrases and voice-card bans
        for phrase, pattern in banned_patterns:
            if pattern.search(check_line):
                banned_count += 1
                findings.append({
                    "rule": "banned_phrase",
                    "severity": "medium",
                    "line": lineno,
                    "match": phrase,
                    "suggestion": f'Replace "{phrase}" with plain, direct wording.',
                    "quote": stripped[:140],
                })

        # Check contrasting AI formula templates
        for rule_id, pattern in CONTRAST_TEMPLATE_PATTERNS:
            m = pattern.search(check_line)
            if m:
                template_count += 1
                findings.append({
                    "rule": rule_id,
                    "severity": "low",
                    "line": lineno,
                    "match": m.group(0)[:80],
                    "suggestion": "State the point directly instead of using a contrasting 'not just X, but Y' formula.",
                    "quote": stripped[:140],
                })

    # Sentence-length rhythm / burstiness check
    prose = _strip_non_prose_for_sentences(text)
    sentences = _split_sentences(prose)
    word_counts = [len(re.findall(r"[A-Za-z0-9'-]+", s)) for s in sentences]
    sentence_count = len(word_counts)
    avg_words = round(sum(word_counts) / sentence_count, 1) if sentence_count else 0.0
    if sentence_count >= 2:
        mean = sum(word_counts) / sentence_count
        std_words = round(math.sqrt(sum((w - mean) ** 2 for w in word_counts) / sentence_count), 1)
    else:
        std_words = 0.0

    rhythm_penalty = 0
    max_words = int(vc.get("max_sentence_words") or 32)
    if sentence_count >= 6 and std_words < 3.5:
        rhythm_penalty += 8
        findings.append({
            "rule": "flat_sentence_rhythm",
            "severity": "low",
            "line": 0,
            "match": f"std={std_words} words across {sentence_count} sentences",
            "suggestion": "Vary sentence lengths (mix crisp short sentences with longer explanations).",
            "quote": "",
        })
    if sentence_count >= 3 and avg_words > max_words:
        rhythm_penalty += 6
        findings.append({
            "rule": "long_avg_sentence",
            "severity": "low",
            "line": 0,
            "match": f"avg={avg_words} words (target <= {max_words})",
            "suggestion": f"Tighten long sentences so the average stays at or below {max_words} words.",
            "quote": "",
        })

    # Deterministic, transparent penalty model
    penalty = min(100, dash_count * 7 + banned_count * 8 + template_count * 5 + rhythm_penalty)
    style_score = max(0, 100 - penalty)
    if style_score >= 85 and not findings:
        style_status = "ok"
    elif style_score >= 85:
        style_status = "ok"
    elif style_score >= 65:
        style_status = "warn"
    else:
        style_status = "danger"

    return {
        "style_score": style_score,
        "style_status": style_status,
        "findings_count": len(findings),
        "findings": findings[:25],
        "voice_card_active": bool(vc["active"]),
        "voice_card_scope": str(vc["scope"]),
        "voice_card_summary": str(vc["summary"]),
        "stats": {
            "sentence_count": sentence_count,
            "avg_sentence_words": avg_words,
            "sentence_std_words": std_words,
            "dash_count": dash_count,
            "banned_count": banned_count,
            "template_count": template_count,
        },
        "style_fix_prompt": build_style_fix_prompt(findings, vc, source_name=source_name),
    }


def lint_file(
    file_path: str | Path,
    course_dir: str | Path | None = None,
    voice_card_path: str | Path | None = None,
) -> dict[str, Any]:
    """Read a UTF-8 Markdown or LaTeX file and run lint_style()."""
    path = Path(file_path).expanduser().resolve()
    text = path.read_text(encoding="utf-8", errors="replace")
    return lint_style(
        text,
        voice_card_path=voice_card_path,
        course_dir=course_dir,
        source_name=path.name,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Transparent pure-stdlib writing style linter.")
    parser.add_argument("--input", required=True, help="Path to .md or .tex draft file")
    parser.add_argument("--course-dir", default="", help="Optional course directory for style-guides/voice_card.md")
    parser.add_argument("--voice-card", default="", help="Optional explicit path to voice_card.md")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    result = lint_file(
        args.input,
        course_dir=args.course_dir or None,
        voice_card_path=args.voice_card or None,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(
            f"Style Match: {result['style_score']}% ({result['style_status']}) | "
            f"Findings: {result['findings_count']} | "
            f"Voice Card: {result['voice_card_scope']}"
        )
        for item in result["findings"][:10]:
            loc = f"L{item['line']}" if item["line"] else "Doc"
            print(f"  - [{loc}] {item['rule']}: {item['suggestion']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
