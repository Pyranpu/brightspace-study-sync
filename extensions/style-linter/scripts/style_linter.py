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
import os
import re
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

_LATEX_SKIP_ENVS: frozenset[str] = frozenset(
    {
        "equation",
        "equation*",
        "align",
        "align*",
        "gather",
        "gather*",
        "multline",
        "multline*",
        "eqnarray",
        "eqnarray*",
        "verbatim",
        "lstlisting",
        "tikzpicture",
    }
)
_LATEX_BEGIN_ENV_RE = re.compile(
    r"\\begin\{("
    + "|".join(re.escape(env) for env in sorted(_LATEX_SKIP_ENVS, key=len, reverse=True))
    + r")\}"
)
_LATEX_REF_CMD_RE = re.compile(
    r"\\(?:cite[pt]?|eqref|pageref|ref|label)(?:\s*\[[^\]]*\]){0,2}\s*\{[^{}]*\}"
)
_LATEX_VERB_RE = re.compile(r"\\verb\*?(.)(?:(?!\1).)*\1")
_TEX_INLINE_FORMAT_CMDS: tuple[str, ...] = ("textbf", "textit", "emph", "underline")
_TEX_INLINE_CMD_RE = re.compile(
    r"\\(?:" + "|".join(_TEX_INLINE_FORMAT_CMDS) + r")\s*\{"
)

_DISPLAY_MATH_RE = re.compile(r"(?<!\\)\$\$.*?(?<!\\)\$\$", re.DOTALL)
_INLINE_MATH_RE = re.compile(r"(?<!\\)\$(?:\\.|[^$\\\n])+(?<!\\)\$")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_NUMERIC_EN_DASH_RE = re.compile(rf"(?<=\d)\s*{EN_DASH}\s*(?=\d)")
_SPACED_EN_DASH_RE = re.compile(rf"\s+{EN_DASH}\s+")
_SPACED_EM_DASH_RE = re.compile(rf"\s*{EM_DASH}\s*")


def _find_repo_root(start: Path | None = None) -> Path:
    """Walk upward from this file to locate the BSS repo root containing plugin.json."""
    origin = (start or Path(__file__).resolve()).resolve()
    search_dirs = (origin, *origin.parents) if origin.is_dir() else origin.parents
    for parent in search_dirs:
        if (parent / "plugin.json").is_file():
            return parent
    return Path(__file__).resolve().parent.parent


def _find_unescaped_percent(text: str, start: int = 0) -> int:
    """Return index of the first unescaped LaTeX % comment delimiter, or -1."""
    i = start
    n = len(text)
    while i < n:
        if text[i] == "%":
            bs = 0
            j = i - 1
            while j >= 0 and text[j] == "\\":
                bs += 1
                j -= 1
            if bs % 2 == 0:
                return i
        i += 1
    return -1


def _strip_tex_environments_from_line(line: str, skip_env: str | None) -> tuple[str, str | None]:
    """Strip unescaped % comments and skipped LaTeX environments from one line."""
    pos = 0
    n = len(line)
    parts: list[str] = []

    while pos < n:
        if skip_env is None:
            comment_idx = _find_unescaped_percent(line, pos)
            begin_match = _LATEX_BEGIN_ENV_RE.search(line, pos)
            if begin_match is None or (comment_idx != -1 and comment_idx < begin_match.start()):
                if comment_idx != -1:
                    parts.append(line[pos:comment_idx])
                else:
                    parts.append(line[pos:])
                break
            parts.append(line[pos : begin_match.start()])
            parts.append(" ")
            skip_env = begin_match.group(1)
            pos = begin_match.end()
        else:
            end_token = f"\\end{{{skip_env}}}"
            end_idx = line.find(end_token, pos)
            if end_idx == -1:
                break
            pos = end_idx + len(end_token)
            skip_env = None

    return "".join(parts), skip_env


def _unwrap_tex_inline_commands(text: str) -> str:
    """Unwrap inline LaTeX formatting commands to inner prose, supporting nesting."""
    out = text
    for _ in range(8):
        parts: list[str] = []
        pos = 0
        changed = False
        while pos < len(out):
            match = _TEX_INLINE_CMD_RE.search(out, pos)
            if match is None:
                parts.append(out[pos:])
                break
            bs = 0
            j = match.start() - 1
            while j >= 0 and out[j] == "\\":
                bs += 1
                j -= 1
            if bs % 2 == 1:
                parts.append(out[pos : match.end()])
                pos = match.end()
                continue
            depth = 1
            idx = match.end()
            while idx < len(out) and depth > 0:
                ch = out[idx]
                if ch == "\\":
                    idx += 2
                    continue
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                idx += 1
            if depth == 0:
                parts.append(out[pos : match.start()])
                parts.append(out[match.end() : idx - 1])
                pos = idx
                changed = True
            else:
                parts.append(out[pos : match.end()])
                pos = match.end()
        out = "".join(parts)
        if not changed:
            break
    return out


def _sanitize_lines(text: str) -> list[tuple[int, str]]:
    """Return (1-based lineno, clean_line) pairs with fences, comments, and TeX blocks stripped."""
    cleaned_lines: list[tuple[int, str]] = []
    in_fence = False
    skip_tex_env: str | None = None

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        if skip_tex_env is None and raw_line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        tex_clean, skip_tex_env = _strip_tex_environments_from_line(raw_line, skip_tex_env)
        if not tex_clean.strip():
            continue
        tex_clean = _LATEX_VERB_RE.sub(" ", tex_clean)
        tex_clean = _LATEX_REF_CMD_RE.sub(" ", tex_clean)
        tex_clean = _unwrap_tex_inline_commands(tex_clean)
        cleaned_lines.append((lineno, tex_clean))

    return cleaned_lines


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
    root = Path(repo_root).expanduser() if repo_root else _find_repo_root()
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
    sanitized = "\n".join(line for _, line in _sanitize_lines(text))
    cleaned = _DISPLAY_MATH_RE.sub(" ", sanitized)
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
    dash_count = 0
    banned_count = 0
    template_count = 0
    raw_lines = text.splitlines()

    for lineno, clean_line in _sanitize_lines(text):
        raw_line = raw_lines[lineno - 1]
        stripped = raw_line.strip()
        if not clean_line.strip() or stripped.startswith("|"):
            continue

        # Remove inline code and math from the line before checking prose patterns
        check_line = _INLINE_CODE_RE.sub("", _INLINE_MATH_RE.sub("", clean_line))
        check_line = re.sub(r"\s{2,}", " ", check_line)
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
    if style_score >= 85:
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


def _resolve_allowed_lint_roots(course_dir: str | Path | None = None) -> list[Path]:
    """Return resolved safe root directories permitted for mcp_lint_style(file_path=...)."""
    roots: list[Path] = []
    if course_dir:
        roots.append(Path(course_dir).expanduser().resolve())
    env_courses = os.environ.get("BRIGHTSPACE_COURSES_ROOT", "").strip()
    if env_courses:
        roots.append(Path(env_courses).expanduser().resolve())
    roots.append(Path.cwd().resolve())
    return roots


def mcp_lint_style(args: dict[str, Any]) -> dict[str, Any]:
    """MCP extension tool handler supporting inline text or file_path."""
    if not isinstance(args, dict):
        raise ValueError("Arguments must be an object.")
    course_dir = str(args.get("course_dir") or "").strip() or None
    voice_card_path = str(args.get("voice_card_path") or "").strip() or None
    file_raw = str(args.get("file_path") or "").strip()

    if file_raw:
        target = Path(file_raw).expanduser().resolve()
        allowed_roots = _resolve_allowed_lint_roots(course_dir)
        if not any(target.is_relative_to(root) for root in allowed_roots):
            raise PermissionError(
                f"file_path '{target}' is outside allowed safe roots."
            )
        if not target.is_file():
            raise FileNotFoundError(f"File not found: {target}")
        return lint_file(target, course_dir=course_dir, voice_card_path=voice_card_path)

    if "text" in args and args["text"] is not None:
        source_name = str(args.get("source_name") or "draft").strip() or "draft"
        return lint_style(
            str(args["text"]),
            voice_card_path=voice_card_path,
            course_dir=course_dir,
            source_name=source_name,
        )

    raise ValueError("Provide either 'text' or 'file_path'.")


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
