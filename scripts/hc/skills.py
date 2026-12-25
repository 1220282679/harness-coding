#!/usr/bin/env python3
"""Skill-library probe for the find_skill capability.

Probes the standard home skill roots (~/.agents/skills, ~/.claude/skills,
~/.codex/skills, ~/.config/opencode/skills, ~/.workbuddy/skills) plus the
project-local .agents/.claude/.codex/.opencode/.workbuddy skill dirs.

Exit codes:
  0 = hit(s) found
  1 = library present, no match
  2 = no usable skill library (no root present, or roots present with no parseable SKILL.md)
  3 = --fixtures self-test mode only: missing fixtures directory or at least one fixture case failed
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
from typing import cast

DEFAULT_ROOTS = [
    "~/.agents/skills",
    "~/.claude/skills",
    "~/.codex/skills",
    "~/.config/opencode/skills",
    "~/.workbuddy/skills",
]
PROJECT_ROOTS = [
    ".agents/skills",
    ".claude/skills",
    ".codex/skills",
    ".opencode/skills",
    ".workbuddy/skills",
]

FIXTURE_QUERY = "validation demo"

Entry = dict[str, str]
Library = dict[str, list[Entry]]

FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---", re.S)
FIELD_RES = {k: re.compile(rf"^{k}:\s*(.+)$", re.M) for k in ("name", "version", "description")}


def parse_skill(skill_md: Path) -> Entry | None:
    try:
        text = skill_md.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None
    block = m.group(1)
    fields: dict[str, str] = {}
    for key, rx in FIELD_RES.items():
        fm = rx.search(block)
        if fm:
            fields[key] = fm.group(1).strip().strip('"')
    if "name" not in fields:
        return None
    fields.setdefault("version", "unknown")
    fields.setdefault("description", "")
    return fields


def scan_roots(roots: list[str]) -> tuple[Library, int]:
    library: Library = {}
    locations_seen = 0
    seen_real: set[Path] = set()
    for root_dir in roots:
        root = Path(root_dir).expanduser()
        if not root.is_dir():
            continue
        locations_seen += 1
        for skill_md in sorted(root.glob("*/SKILL.md")):
            real = skill_md.resolve()
            if real in seen_real:
                continue
            seen_real.add(real)
            fields = parse_skill(skill_md)
            if not fields:
                continue
            entry = dict(fields, root=str(root), path=str(skill_md))
            library.setdefault(fields["name"], []).append(entry)
    return library, locations_seen


def match(library: Library, query: str) -> list[tuple[int, Entry]]:
    terms = [t for t in re.split(r"\W+", query.lower()) if t]
    if not any(len(t) >= 2 for t in terms) and terms:
        terms = [query.lower().strip()]
    else:
        terms = [t for t in terms if len(t) >= 2]
    scored: list[tuple[int, Entry]] = []
    for entries in library.values():
        for e in entries:
            name_hay = e["name"].lower()
            desc_hay = e["description"].lower()
            score = sum(2 for t in terms if t in name_hay)
            score += sum(1 for t in terms if t in desc_hay)
            if score > 0:
                scored.append((score, e))
    scored.sort(key=lambda se: -se[0])
    return scored


def drift_warnings(library: Library) -> list[str]:
    warns: list[str] = []
    for name, entries in sorted(library.items()):
        if len(entries) < 2:
            continue
        versions = {e["version"] for e in entries}
        if len(versions) > 1:
            detail = " vs ".join(f"v{e['version']} ({e['root']})" for e in entries)
            warns.append(f"DRIFT: '{name}' {detail} -- trust none until resolved")
    return warns


def print_hits(scored: list[tuple[int, Entry]]) -> None:
    for score, e in scored:
        print(f"{e['name']}  v{e['version']}  [score {score}]  {e['path']}")
        if e["description"]:
            desc = e["description"][:110] + ("..." if len(e["description"]) > 110 else "")
            print(f"    {desc}")


def run(query: str, roots: list[str]) -> int:
    library, locations_seen = scan_roots(roots)
    for w in drift_warnings(library):
        print(w, file=sys.stderr)
    if not library:
        if locations_seen:
            print(
                f"{locations_seen} skill-library root(s) present but no "
                "parseable SKILL.md in any of them -- check dir layout "
                "(<skill>/SKILL.md) and frontmatter",
                file=sys.stderr,
            )
        else:
            print("no skill library found in any standard location", file=sys.stderr)
        return 2
    scored = match(library, query)
    if not scored:
        print(f"no match for '{query}' -- conditional skill not enabled")
        return 1
    print_hits(scored)
    return 0


def run_fixtures(fixtures_dir: Path) -> int:
    if not fixtures_dir.is_dir():
        print(f"FAIL: fixtures directory not found: {fixtures_dir}")
        return 3
    cases = sorted(p for p in fixtures_dir.iterdir() if p.is_dir())
    if not cases:
        print(f"FAIL: no fixture cases under {fixtures_dir}")
        return 3
    allowed = {"query", "exit", "drift"}
    ok = True
    for case in cases:
        expect: dict[str, str] = {}
        errors: list[str] = []
        exp_file = case / ".expect"
        if not exp_file.is_file():
            errors.append("missing .expect file")
        else:
            try:
                exp_text = exp_file.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                errors.append(f"cannot read .expect: {exc}")
            else:
                for raw in exp_text.splitlines():
                    line = raw.strip()
                    if not line:
                        continue
                    if "=" not in line:
                        errors.append(f"unrecognized .expect line: {line!r}")
                        continue
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip()
                    if key not in allowed:
                        errors.append(f"unknown .expect key '{key}'")
                    elif key in expect:
                        errors.append(f"duplicate .expect key '{key}'")
                    else:
                        expect[key] = val
        want_exit = -1
        if "exit" in expect:
            try:
                want_exit = int(expect["exit"])
            except ValueError:
                errors.append(f"invalid .expect value for 'exit': {expect['exit']!r} (expected an integer)")
        elif not errors:
            errors.append("missing required .expect key 'exit'")
        want_drift = expect.get("drift", "none")
        if want_drift not in ("warn", "none"):
            errors.append(f"invalid .expect value for 'drift': {want_drift!r} (expected 'warn' or 'none')")
        if errors:
            ok = False
            print(f"FAIL: {case.name} (malformed .expect: {'; '.join(errors)})")
            continue
        query = expect.get("query", FIXTURE_QUERY)
        roots = [str(d) for d in sorted(case.iterdir()) if d.is_dir()]
        library, _ = scan_roots(roots)
        warns = drift_warnings(library)
        if not library:
            code = 2
        elif match(library, query):
            code = 0
        else:
            code = 1
        got_drift = "warn" if warns else "none"
        passed = code == want_exit and got_drift == want_drift
        ok = ok and passed
        print(
            f"{'PASS' if passed else 'FAIL'}: {case.name} "
            f"(exit={code} want {want_exit}; drift={got_drift} want {want_drift})"
        )
    return 0 if ok else 3


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Skill-library probe (find_skill fallback)")
    ap.add_argument("query", nargs="?", help="search terms, e.g. 'clarification questions'")
    ap.add_argument("--root", action="append", default=[], help="probe these library roots instead of the defaults")
    ap.add_argument("--fixtures", type=Path, metavar="DIR", help="self-test mode: run fixture cases under DIR and exit")
    args = ap.parse_args(argv)
    fixtures = cast(Path | None, args.fixtures)
    if fixtures is not None:
        return run_fixtures(fixtures)
    query = cast(str | None, args.query)
    if not query:
        ap.error("a query is required unless --fixtures is used")
    roots = cast(list[str], args.root) if args.root else DEFAULT_ROOTS + PROJECT_ROOTS
    return run(query, roots)


if __name__ == "__main__":
    raise SystemExit(main())
