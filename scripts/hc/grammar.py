#!/usr/bin/env python3
"""Grammar layer for harness-coding v3.

Pure text parsing: the single source for regexes, field names, enums and
line-level syntax helpers. No I/O, no imports from other hc modules.
"""

from __future__ import annotations

from collections.abc import Collection
import re

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\Z")
AC_RE = re.compile(r"^[ \t]*-[ \t]*(AC-[1-9]\d*)(?:[ \t]*\[([^\]]+)\])?[ \t]*:[ \t]*(.*)$", re.M)
# Any bullet that labels itself AC-.../AC<n> (optionally with a checkbox) must parse as an AC.
AC_LIKE_RE = re.compile(r"^[ \t]*-[ \t]*(?:\[[^\]]*\][ \t]*)?AC(?:-\S*|\d\w*)?(?=[ \t]|:|\[|$)")
AC_REF_RE = re.compile(r"^AC-[1-9]\d*\Z")
TASK_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s*(T[1-9]\d*)\s*\(([^)]*)\)\s*:(.*)$")
# Missing task id but checkbox + AC label (`- [ ] (AC-1): ...`) is task-like, not prose.
# Task-like also covers typo ids (T2x, T-2, t2), non-dash bullets, and a bare checkbox line.
TASK_LIKE_RE = re.compile(
    r"^[ \t]*(?:[-*+][ \t]*(?:\[[^\]]*\][ \t]*)?|\[[^\]]*\][ \t]*)"
    r"(?:[Tt]-?\d[\w-]*\b|[Tt][ \t]*\([^)]*\)[ \t]*:|\([ \t]*AC[^)]*\))"
)
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
REVIEW_RE = re.compile(r"^\s*-\s*(R\d+)\s*\[([^\]]+)\]\s*:?(\s*.*)$")
# Review entries are dash bullets; any other bullet/checkbox/bare-ids/typo/lowercase form is review-like.
REVIEW_LIKE_RE = re.compile(
    r"^[ \t]*(?:[-*+][ \t]*(?:\[[^\]]*\][ \t]*)?|\[[^\]]*\][ \t]*)?[Rr]-?\d[\w-]*(?=[ \t]|:|\[|$)"
)
GATE_NA_RE = re.compile(r"GATE-NA\((\w+)\)")
ADR_LINK_RE = re.compile(r"→\s*(docs/adr/[^\s)]+?\.md)")

EXEMPT_GATES: tuple[str, ...] = ("lint", "format", "type", "build", "test")
RUN_GATES: tuple[str, ...] = (*EXEMPT_GATES, "contract")
METHODS: tuple[str, ...] = ("sdd", "adr", "cdd", "bdd", "tdd")
LEVELS: tuple[str, ...] = ("blocker", "major", "minor")
PROFILE_SIGNATURES: tuple[str, ...] = ("spec.md", "intent.md")
HEAD_FIELDS: tuple[str, ...] = ("Method", "Evidence", "Contract", "Assumptions", "Quality-Gates")

ASSUMPTION_LINE_RE = re.compile(
    r"^\s*[-*+]\s*A\d+\s*(?:\[(confirmed|unconfirmed)\]\s*(\[risk=safety\])?)?\s*:\s*(.*\S)\s*$"
)
HEADER_FIELD_ANY_RE = re.compile(rf"^[ \t]*({'|'.join(HEAD_FIELDS)})\s*:")
HEADER_FIELD_RE = re.compile(HEADER_FIELD_ANY_RE.pattern + r"\s*(.*)$")

ASSUMPTION_ID_RE = re.compile(r"^\s*[-*+]\s*(A\d+)\b")
TASK_ID_RE = re.compile(r"^T[1-9]\d*\Z")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
SHA256_RE = re.compile(r"^[0-9a-f]{64}\Z")
HEAD_RE = re.compile(r"^[0-9a-f]{4,40}\Z")

JOURNAL_REQUIRED_FIELDS: tuple[tuple[str, type], ...] = (
    ("ts", str),
    ("slug", str),
    ("task", str),
    ("gate", str),
    ("cmd", str),
    ("exit", int),
    ("out_sha", str),
    ("head", str),
)

_CLAUSE_KEY_RE = re.compile(r"^(?:verify\s*:|verify\s*\[|GATE-NA\s*\(|TDD-NA\s*\(|(?i:Output)\s*:)")
_VERIFY_CLAUSE_RE = re.compile(r"^verify(?:\s*:|\[[^\]]*\]\s*:)")
_OUTPUT_CLAUSE_RE = re.compile(r"^Output\s*:", re.IGNORECASE)
_GATE_NA_CLAUSE_RE = re.compile(r"^GATE-NA\((\w+)\)(?:[ \t]*:[^\n]*)?[ \t]*\Z")
_TDD_NA_CLAUSE_RE = re.compile(r"^TDD-NA\(\s*([^)]*)\)[ \t]*\Z")
_DECLARATION_RE = re.compile(r"^\s*-\s*GATE-NA\((\w+)\)\s*:\s*(.*)$")


_SECTION_HEADING_RE = re.compile(r"^ {0,3}##(?=[ \t]|$)[ \t]*(.*)$", re.M)


def _section_name(match: re.Match[str]) -> str:
    return re.sub(r"(?:^|[ \t]+)#+[ \t]*$", "", match[1]).strip()


def head_region(text: str) -> str:
    """Return everything before the first '## ' style heading."""
    m = _SECTION_HEADING_RE.search(text)
    return text[: m.start()] if m else text


def has_section(text: str, name: str) -> bool:
    """True when an active '## <name>' heading exists (comments/code ignored)."""
    return active_section_bounds(text, name) is not None


def section(text: str, name: str) -> str:
    """Return the body of a '## <name>' section ('' when absent)."""
    lines = visible_lines(text)
    bounds = _section_bounds(lines, name)
    if bounds is None:
        return ""
    start, end = bounds
    return "\n".join(lines[start + 1 : end]).strip()


def duplicate_sections(text: str, names: Collection[str]) -> list[str]:
    """Return names whose '## <name>' heading appears more than once."""
    counts: dict[str, int] = {}
    for line in visible_lines(text):
        if m := _SECTION_HEADING_RE.match(line):
            name = _section_name(m)
            counts[name] = counts.get(name, 0) + 1
    return [name for name in names if counts.get(name, 0) > 1]


def without_sections(text: str, names: Collection[str]) -> str:
    out: list[str] = []
    skip = False
    for line in visible_lines(text):
        m = _SECTION_HEADING_RE.match(line)
        if m:
            skip = _section_name(m) in names
            continue
        if not skip:
            out.append(line)
    return "\n".join(out)


def without_comments(text: str) -> str:
    """HTML comments never count as active content; an unclosed comment runs to EOF.

    Fenced code blocks are blanked in the same pass, so every structural scan
    (sections, fields, tasks, ACs, reviews, exemptions) shares the line view
    used by migration section lookup.
    """
    return "\n".join(visible_lines(text))


def strip_code_and_comments(text: str) -> str:
    return without_comments(text)


def header_field_entries(text: str) -> list[tuple[str, str]]:
    """Return every active Method/Evidence/Contract/Assumptions field in the head region."""
    clean = strip_code_and_comments(text)
    entries: list[tuple[str, str]] = []
    for line in head_region(clean).splitlines():
        m = HEADER_FIELD_RE.match(line)
        if m:
            entries.append((m.group(1), m.group(2).strip()))
    return entries


def field_entries(text: str, names: Collection[str]) -> list[tuple[str, str]]:
    """Return active 'Name:' entries in the head region for the given names."""
    clean = strip_code_and_comments(text)
    entries: list[tuple[str, str]] = []
    for line in head_region(clean).splitlines():
        for name in names:
            m = re.match(rf"^[ \t]*{re.escape(name)}:[ \t]*(.*)$", line)
            if m:
                entries.append((name, m.group(1).strip()))
                break
    return entries


def header_fields(text: str) -> dict[str, str]:
    """Parse Method/Evidence/Contract fields from the head region only."""
    fields: dict[str, str] = {}
    for name, value in header_field_entries(text):
        if name not in fields:
            fields[name] = value
    return fields


def misplaced_header_fields(text: str) -> list[str]:
    """Header-like lines appearing after the first '##' heading."""
    clean = strip_code_and_comments(text)
    m = _SECTION_HEADING_RE.search(clean)
    if not m:
        return []
    body = clean[m.start() :]
    found: list[str] = []
    for line in body.splitlines():
        fm = HEADER_FIELD_ANY_RE.match(line)
        if fm and fm.group(1) not in found:
            found.append(fm.group(1))
    return found


def assumption_blocks(text: str) -> list[list[str]]:
    """Return bullet lines grouped by each head-region Assumptions: block.

    Takes the whole document text, internally limits itself to head_region.
    A block ends at the first non-empty line that is not a bullet line
    ('-', '*', or '+'; '*' and '+' require whitespace, end of line, or an
    alphanumeric next char so bold prose does not look like a bullet);
    later Assumptions: headers in the head region start further blocks so
    duplicate headers/ids stay visible to validation.
    """
    clean = strip_code_and_comments(text)
    lines = head_region(clean).splitlines()
    blocks: list[list[str]] = []
    in_block = False
    for line in lines:
        header = re.match(r"^[ \t]*Assumptions\s*:(.*)$", line)
        if header:
            in_block = True
            blocks.append([])
            inline = header.group(1).strip()
            if inline:
                blocks[-1].append(inline)
            continue
        if not in_block:
            continue
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("-") or re.match(r"^[*+](?:[ \t]|$|[A-Za-z0-9])", stripped):
            blocks[-1].append(stripped)
        else:
            in_block = False
    return blocks


def assumption_block(text: str) -> list[str]:
    """Return the bullet lines of every head-region Assumptions: block."""
    return [line for block in assumption_blocks(text) for line in block]


def assumption_id(line: str) -> str | None:
    """Return the A<n> id of an assumption bullet, or None."""
    m = ASSUMPTION_ID_RE.match(line)
    return m.group(1) if m else None


def parse_assumption(line: str) -> tuple[str | None, bool, str] | None:
    """Parse an assumption bullet; None when malformed.

    Returns (status, has_risk_tag, text). [risk=safety] is only valid
    immediately after [unconfirmed].
    """
    m = ASSUMPTION_LINE_RE.match(line)
    if not m:
        return None
    status = m.group(1)
    risk = m.group(2) == "[risk=safety]"
    if risk and status != "unconfirmed":
        return None
    return (status, risk, m.group(3))


def parse_methods(value: str) -> tuple[list[str], list[str]]:
    """Split a Method value into (valid unique methods, invalid unique values)."""
    tokens = [t for t in re.split(r"[,\s]+", value.strip()) if t]
    valid: list[str] = []
    invalid: list[str] = []
    for token in tokens:
        if token in METHODS:
            if token not in valid:
                valid.append(token)
        elif token not in invalid:
            invalid.append(token)
    return valid, invalid


def parse_ac_refs(refs: str) -> tuple[list[str], list[str]]:
    """Split a task's '(AC-...)' label into (valid unique AC refs, invalid tokens)."""
    valid: list[str] = []
    invalid: list[str] = []
    for token in (part for part in re.split(r"[,\s]+", refs.strip()) if part):
        if AC_REF_RE.match(token):
            if token not in valid:
                valid.append(token)
        elif token not in invalid:
            invalid.append(token)
    return valid, invalid


def split_clause_segments(tail: str) -> list[str]:
    """Split a task tail at semicolons that precede a known clause key.

    Description text is never quoted (apostrophes like "don't" must not hide
    later clauses). Quotes only shield semicolons inside verify commands.
    """
    segments: list[str] = []
    start = 0
    in_clause = _CLAUSE_KEY_RE.match(tail.lstrip()) is not None
    track_quotes = in_clause and _VERIFY_CLAUSE_RE.match(tail.lstrip()) is not None
    quote: str | None = None
    i = 0
    n = len(tail)
    while i < n:
        ch = tail[i]
        if in_clause and track_quotes:
            if quote is not None:
                if quote == '"' and ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in ('"', "'"):
                quote = ch
                i += 1
                continue
        if ch == ";" and _CLAUSE_KEY_RE.match(tail[i + 1 :].lstrip()):
            segments.append(tail[start:i])
            start = i + 1
            in_clause = True
            rest = tail[start:].lstrip()
            track_quotes = _VERIFY_CLAUSE_RE.match(rest) is not None
            quote = None
        i += 1
    segments.append(tail[start:])
    return segments


def _clean_cmd(cmd: str) -> str:
    text = cmd.strip()
    while text.endswith(";"):
        text = text[:-1].rstrip()
    return text


def task_description(tail: str) -> str:
    """Return the leading description segment of a task tail, or '' when absent."""
    if _CLAUSE_KEY_RE.match(tail.lstrip()):
        return ""
    segments = split_clause_segments(tail)
    return segments[0].strip() if segments else ""


def parse_gate_na(tail: str) -> list[str]:
    """Return GATE-NA gates used as clauses in a task tail."""
    gates: list[str] = []
    for seg in split_clause_segments(tail):
        m = _GATE_NA_CLAUSE_RE.match(seg.strip())
        if m:
            gates.append(m.group(1))
    return gates


def parse_tdd_na(tail: str) -> list[str]:
    """Return TDD-NA reasons used as clauses in a task tail."""
    reasons: list[str] = []
    for seg in split_clause_segments(tail):
        m = _TDD_NA_CLAUSE_RE.match(seg.strip())
        if m:
            reasons.append(m.group(1))
    return reasons


def output_clause_values(tail: str) -> list[str]:
    """Return the value of every Output: clause (empty values included)."""
    values: list[str] = []
    for seg in split_clause_segments(tail):
        s = seg.strip()
        m = _OUTPUT_CLAUSE_RE.match(s)
        if m:
            values.append(s[m.end() :].strip())
    return values


def malformed_verify_clauses(tail: str) -> list[str]:
    """Return clause-position verify[...] segments that fail the verify syntax."""
    bad: list[str] = []
    for seg in split_clause_segments(tail):
        s = seg.strip()
        if re.match(r"^verify\s*\[", s) and not re.match(r"^verify\[[^\]]*\]\s*:", s):
            bad.append(s)
    return bad


def malformed_gate_na_clauses(tail: str) -> list[str]:
    """Return clause-position GATE-NA segments that fail the gate syntax."""
    bad: list[str] = []
    for seg in split_clause_segments(tail):
        s = seg.strip()
        if re.match(r"^GATE-NA\s*\(", s) and not _GATE_NA_CLAUSE_RE.match(s):
            bad.append(s)
    return bad


def malformed_tdd_na_clauses(tail: str) -> list[str]:
    """Return clause-position TDD-NA segments that fail the reason syntax."""
    bad: list[str] = []
    for seg in split_clause_segments(tail):
        s = seg.strip()
        if re.match(r"^TDD-NA\s*\(", s) and not _TDD_NA_CLAUSE_RE.match(s):
            bad.append(s)
    return bad


def parse_verify_clauses(tail: str) -> list[tuple[str | None, str]]:
    """Extract ordered verify clauses (tag=None means flat verify:)."""
    clauses: list[tuple[str | None, str]] = []
    for seg in split_clause_segments(tail):
        s = seg.strip()
        flat = re.match(r"^verify\s*:\s*(.*)$", s)
        if flat:
            clauses.append((None, _clean_cmd(flat.group(1))))
            continue
        tagged = re.match(r"^verify\[([^\]]*)\]\s*:\s*(.*)$", s)
        if tagged:
            clauses.append((tagged.group(1).strip(), _clean_cmd(tagged.group(2))))
    return clauses


def verify_command(clauses: list[tuple[str | None, str]], gate: str) -> str | None:
    """Resolve the command for a gate.

    An explicit matching tag always wins (even when empty, which blocks the
    flat fallback). The flat verify: clause is only a fallback for test.
    """
    for tag, cmd in clauses:
        if tag == gate:
            return cmd
    if gate == "test":
        for tag, cmd in clauses:
            if tag is None:
                return cmd
    return None


def is_task_like(line: str) -> bool:
    return bool(TASK_LIKE_RE.match(line))


def is_review_like(line: str) -> bool:
    return bool(REVIEW_LIKE_RE.match(line))


def field(text: str, name: str) -> str:
    """Read an active 'Name:' value from the head region (above first '##')."""
    clean = head_region(strip_code_and_comments(text))
    m = re.search(rf"^[ \t]*{re.escape(name)}:[ \t]*(.*)$", clean, re.M)
    return m.group(1).strip() if m else ""


def gate_declarations(text: str) -> list[tuple[str, str]]:
    """Parse '- GATE-NA(<gate>): <reason + scope>' lines from a section."""
    clean = strip_code_and_comments(text)
    declarations: list[tuple[str, str]] = []
    for line in clean.splitlines():
        m = _DECLARATION_RE.match(line)
        if m:
            declarations.append((m.group(1), m.group(2).strip()))
    return declarations


def adr_links(plan_text: str) -> list[str]:
    clean = strip_code_and_comments(plan_text)
    links: list[str] = []
    for line in clean.splitlines():
        if re.match(r"^\s*-\s*AD-\d+\s*:", line):
            for link in ADR_LINK_RE.findall(line):
                if link not in links:
                    links.append(link)
    return links


def malformed_gate_declarations(text: str) -> list[str]:
    """Return GATE-NA bullet lines under a declarations section that fail the declaration syntax."""
    clean = strip_code_and_comments(text)
    bad: list[str] = []
    for line in clean.splitlines():
        stripped = line.strip()
        if re.match(r"^-\s*GATE-NA\b", stripped) and not _DECLARATION_RE.match(line):
            bad.append(stripped)
    return bad


def visible_lines(text: str) -> list[str]:
    """Return per-line text with HTML comments and fenced code blanked, keeping line count."""
    raw = text.splitlines()
    out: list[str] = []
    fence_char = ""
    fence_len = 0
    in_comment = False
    for line in raw:
        if fence_len:
            closing = re.match(rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", line)
            if closing:
                fence_char = ""
                fence_len = 0
            out.append("")
            continue
        kept: list[str] = []
        i = 0
        while i < len(line):
            if in_comment:
                end = line.find("-->", i)
                if end == -1:
                    i = len(line)
                    break
                in_comment = False
                i = end + 3
            else:
                start = line.find("<!--", i)
                if start == -1:
                    kept.append(line[i:])
                    break
                kept.append(line[i:start])
                in_comment = True
                i = start + 4
        visible = "".join(kept)
        opening = _FENCE_OPEN_RE.match(visible)
        if opening:
            marker, info = opening.groups()
            if not (marker[0] == "`" and "`" in info):
                fence_char = marker[0]
                fence_len = len(marker)
                out.append("")
                continue
        out.append(visible)
    return out


def active_section_bounds(text: str, name: str) -> tuple[int, int] | None:
    """Return (heading_line, next_active_heading_line) indices for a '## <name>' section."""
    return _section_bounds(visible_lines(text), name)


def _section_bounds(visible: list[str], name: str) -> tuple[int, int] | None:
    start: int | None = None
    for idx, line in enumerate(visible):
        m = _SECTION_HEADING_RE.match(line)
        if m is None:
            continue
        if start is None:
            if _section_name(m) == name:
                start = idx
        else:
            return start, idx
    if start is not None:
        return start, len(visible)
    return None
