#!/usr/bin/env python3
"""On-demand traceable view (stdout only, never persisted)."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys

from hc import artifacts, grammar, journal

BASE_CANDIDATES = ("origin/main", "origin/master", "main", "master")


def git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    except OSError as exc:
        # No git on PATH (or not executable): behave like a failed git command so
        # pick_base()/diff degrade to the documented "(no base ref found ...)".
        return subprocess.CompletedProcess[str](["git", *args], 127, "", str(exc))


def pick_base(root: Path) -> str | None:
    for ref in BASE_CANDIDATES:
        if git(root, "rev-parse", "--verify", "--quiet", ref).returncode == 0:
            return ref
    return None


def _render_journal(d: Path, spec_text: str) -> list[str]:
    if grammar.header_fields(spec_text).get("Evidence", "") != "journal":
        return []
    records, errors = journal.read_records(d / "evidence.jsonl", expected_slug=d.resolve().name)
    if not records and not errors:
        return ["(no journal records)"]
    invalid_lines: set[int] = set()
    other_errors: list[str] = []
    for err in errors:
        m = re.search(r"line (\d+):", err)
        if m:
            invalid_lines.add(int(m.group(1)))
        else:
            other_errors.append(err)
    lines: list[str] = []
    for record in records:
        lines.append(
            f"- {record.task} {record.gate} exit={record.exit_code} "
            f"head={record.head} {record.ts} out_sha={record.out_sha[:12]}"
        )
    lines.extend(f"- (invalid record: line {n})" for n in sorted(invalid_lines))
    lines.extend(f"- (journal error: {err})" for err in other_errors)
    return lines or ["(no journal records)"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="on-demand traceable view (stdout only, never persisted)")
    ap.add_argument("task_dir", help="specs/<slug> directory (spec/plan/tasks or intent)")
    ap.add_argument("--base", help="base ref for the diff (default: merge-base with main/master)")
    args = ap.parse_args(argv)

    d = Path(args.task_dir)
    precondition = artifacts.directory_precondition(d)
    if precondition is not None:
        print(f"error: {precondition}", file=sys.stderr)
        return 1

    try:
        chain = artifacts.load_chain(d)
    except artifacts.ArtifactReadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if chain is None:
        print(
            f"error: no spec.md (full profile) or intent.md (standard profile) found: {d}",
            file=sys.stderr,
        )
        return 1
    spec = chain.spec_text
    intent = chain.intent_text
    tasks = chain.tasks_text
    using_intent = chain.profile == "standard"

    print(f"# Traceable view: {d.resolve().name}")
    print("\n## Requirement")
    req = grammar.field(intent, "Intent") if using_intent else grammar.field(spec, "Requirement")
    print(f"- {req or '(not found)'}")

    print("\n## Change List")
    root = artifacts.repository_root(d, fallback=d.resolve())
    in_repo = git(root, "rev-parse", "--show-toplevel").returncode == 0
    base = (args.base or pick_base(root)) if in_repo else None
    if not in_repo:
        print("(no base ref found, diff skipped because the target Git repository is unavailable)")
    elif base:
        mb = git(root, "merge-base", "--", "HEAD", base)
        if mb.returncode == 0:
            stat = git(root, "diff", "--stat", mb.stdout.strip(), "--")
            if stat.returncode == 0:
                print(stat.stdout.strip() or "(no code changes)")
            else:
                print(f"(git diff failed: {stat.stderr.strip() or stat.returncode})")
        else:
            print(f"(git merge-base failed for {base}, diff skipped)")
    else:
        print("(no base ref found, diff skipped -- pass --base <ref> to enable)")

    print("\n## Verification Results")
    task_lines: list[str] = []
    active_tasks = grammar.without_sections(tasks, artifacts.TASK_EXCLUDED_SECTIONS) if tasks else ""
    for line in active_tasks.splitlines():
        if grammar.is_task_like(line):
            task_lines.append(line.strip())
    if using_intent:
        verify = grammar.field(intent, "Verify")
        if verify:
            task_lines.append(f"intent verify: {verify}")
        for line in grammar.section(intent, "Intent Additions").splitlines():
            stripped = line.strip()
            if stripped.startswith("- "):
                task_lines.append(f"intent addition: {stripped[2:]}")
    if task_lines:
        for line in task_lines:
            print(f"- {line}")
    else:
        print("- (no task entries)")

    print("\n## Remaining Risks (Deferred)")
    deferred = grammar.section(tasks, "Deferred")
    print(deferred or "- none")

    journal_lines = _render_journal(d, spec)
    if journal_lines:
        print("\n## Journal Evidence")
        for line in journal_lines:
            print(line)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
