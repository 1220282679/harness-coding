#!/usr/bin/env python3
"""CLI for artifact-check: validation, fixtures, flow, gates, conformance."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

from hc import artifacts, conformance, flow, gates, report, validate

ROOT = Path(__file__).resolve().parent.parent.parent


def _expect_lines(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]


def _run_flow_fixture(case: Path) -> tuple[bool, str]:
    lines = _expect_lines(case / ".expect")
    expected: dict[str, str] = {}
    want_errs: list[str] = []
    for line in lines[1:]:
        if line.startswith("err="):
            want_errs.append(line[len("err=") :])
        elif "=" in line:
            key, val = line.split("=", 1)
            expected[key.strip()] = val.strip()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        specs = work / "specs"
        slug_dirs = sorted(p for p in specs.iterdir() if p.is_dir()) if specs.is_dir() else []
        if not slug_dirs:
            return False, "flow fixture has no specs/<slug> directory"
        slug_dir = slug_dirs[0]
        cfg_path = work / "references" / "flow.toml"
        try:
            cfg = flow.load_flow(work / "references") if cfg_path.is_file() else None
            proj = flow.project(slug_dir, work, cfg)
        except flow.FlowConfigError as exc:
            actual = {"profile": "none", "node": "none", "next": "none", "suggest": "none", "prompt": "none"}
            err_pool = str(exc)
            got_exit = 1
        else:
            if proj is None:
                actual = {"profile": "none", "node": "none", "next": "none", "suggest": "none", "prompt": "none"}
                err_pool = "no artifacts found (no spec.md or intent.md to project)"
                got_exit = 1
            else:
                actual = {
                    "profile": proj.profile,
                    "node": proj.node,
                    "next": proj.next_task,
                    "suggest": "; ".join(proj.suggestions) if proj.suggestions else "none",
                    "prompt": proj.prompt or "none",
                }
                parts = list(proj.blockers)
                if proj.summary is not None:
                    parts.append(proj.summary)
                err_pool = "\n".join(parts)
                got_exit = proj.exit_code
        details: list[str] = []
        for key, want in expected.items():
            if key == "exit":
                if got_exit != int(want):
                    details.append(f"exit={got_exit} want {want}")
            elif actual.get(key) != want:
                details.append(f"{key}={actual.get(key)} want {want}")
        for want in want_errs:
            if want not in err_pool:
                details.append(f"missing error substring: {want} (got {err_pool!r})")
        return not details, "; ".join(details)


def _run_gate_fixture(case: Path) -> tuple[bool, str]:
    lines = _expect_lines(case / ".expect")
    expected: dict[str, str] = {}
    want_errs: list[str] = []
    for line in lines[1:]:
        if line.startswith("err="):
            want_errs.append(line[len("err=") :])
        elif "=" in line:
            key, val = line.split("=", 1)
            expected[key.strip()] = val.strip()
    task_id = expected.get("task", "")
    gate = expected.get("gate", "")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        specs = work / "specs"
        slug_dirs = sorted(p for p in specs.iterdir() if p.is_dir()) if specs.is_dir() else []
        if not slug_dirs:
            return False, "gate fixture has no specs/<slug> directory"
        slug_dir = slug_dirs[0]
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            got_exit = gates.run_gate(slug_dir, task_id, gate, root=work)
        evidence = slug_dir / "evidence.jsonl"
        records = 0
        if evidence.is_file():
            try:
                evidence_text = evidence.read_text(encoding="utf-8", errors="replace")
            except OSError:
                evidence_text = ""
            records = len([line for line in evidence_text.splitlines() if line.strip()])
        details: list[str] = []
        want_exit = expected.get("exit")
        if want_exit is not None and got_exit != int(want_exit):
            details.append(f"exit={got_exit} want {want_exit}")
        want_records = expected.get("records")
        if want_records is not None and records != int(want_records):
            details.append(f"records={records} want {want_records}")
        output = out_buf.getvalue() + err_buf.getvalue()
        for want in want_errs:
            if want not in output:
                details.append(f"missing output substring: {want}")
        return not details, "; ".join(details)


def _parse_kv_expect(case: Path) -> tuple[dict[str, str], list[str], list[str]]:
    lines = _expect_lines(case / ".expect")
    expected: dict[str, str] = {}
    outs: list[str] = []
    errs: list[str] = []
    for line in lines[1:]:
        if line.startswith("out="):
            outs.append(line[len("out=") :])
        elif line.startswith("err="):
            errs.append(line[len("err=") :])
        elif "=" in line:
            key, val = line.split("=", 1)
            expected[key.strip()] = val.strip()
    return expected, outs, errs


def _slug_dir(work: Path) -> Path | None:
    specs = work / "specs"
    slug_dirs = sorted(p for p in specs.iterdir() if p.is_dir()) if specs.is_dir() else []
    return slug_dirs[0] if slug_dirs else None


def _run_next_fixture(case: Path) -> tuple[bool, str]:
    expected, _outs, _errs = _parse_kv_expect(case)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        slug_dir = _slug_dir(work)
        if slug_dir is None:
            return False, "next fixture has no specs/<slug> directory"
        lines, got_exit = flow.next_projection(slug_dir, work)
    details: list[str] = []
    if len(lines) != 3:
        details.append(f"expected exactly 3 lines, got {len(lines)}: {lines!r}")
    actual: dict[str, str] = {}
    for idx, key in enumerate(("task", "verify", "open_blocking")):
        got_line = lines[idx] if idx < len(lines) else "<missing>"
        prefix, sep, value = got_line.partition(": ")
        if not sep or prefix != key:
            details.append(f"line {idx + 1} is {got_line!r} (want prefix {key!r})")
        actual[key] = value
    for key, want in expected.items():
        if key == "exit":
            if got_exit != int(want):
                details.append(f"exit={got_exit} want {want}")
        elif key in actual and actual[key] != want:
            details.append(f"{key}={actual[key]!r} want {want!r}")
    return not details, "; ".join(details)


def _run_report_fixture(case: Path) -> tuple[bool, str]:
    expected, outs, errs = _parse_kv_expect(case)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        slug_dir = _slug_dir(work)
        if slug_dir is None:
            return False, "report fixture has no specs/<slug> directory"
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            got_exit = report.main([str(slug_dir)])
        output = out_buf.getvalue()
        err_output = err_buf.getvalue()
    details: list[str] = []
    want_exit = expected.get("exit")
    if want_exit is not None and got_exit != int(want_exit):
        details.append(f"exit={got_exit} want {want_exit}")
    for want in outs:
        if want not in output:
            details.append(f"missing output substring: {want}")
    for want in errs:
        if want not in err_output:
            details.append(f"missing err substring: {want} (stderr={err_output!r})")
    return not details, "; ".join(details)


def _snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def _run_cli_fixture(case: Path) -> tuple[bool, str]:
    expected, outs, errs = _parse_kv_expect(case)
    args = shlex.split(expected.get("args", ""))
    if not args:
        return False, "cli fixture missing args="
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        before = _snapshot(work) if expected.get("unchanged") == "1" else None
        script = ROOT / "scripts" / "artifact-check.py"
        proc = subprocess.run(
            [sys.executable, str(script), *args],
            cwd=work,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        changed = before is not None and _snapshot(work) != before
    details: list[str] = []
    want_exit = expected.get("exit")
    if want_exit is not None and proc.returncode != int(want_exit):
        details.append(f"exit={proc.returncode} want {want_exit}")
    if changed:
        details.append("files changed although unchanged=1 was expected")
    for want in outs:
        if want not in proc.stdout:
            details.append(f"missing stdout substring: {want} (stdout={proc.stdout!r})")
    combined = proc.stdout + proc.stderr
    for want in errs:
        if want not in combined:
            details.append(f"missing output substring: {want} (output={combined!r})")
    return not details, "; ".join(details)


def _run_conformance_fixture(case: Path) -> tuple[bool, str]:
    expected, outs, errs = _parse_kv_expect(case)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        work.mkdir(parents=True)
        shutil.copytree(ROOT / "references", work / "references")
        shutil.copy2(ROOT / "SKILL.md", work / "SKILL.md")
        overlay = case / "references"
        if overlay.is_dir():
            for src in sorted(overlay.rglob("*")):
                if src.is_file():
                    dst = work / "references" / src.relative_to(overlay)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            got_exit = conformance.run(work / "references")
        output = buf.getvalue()
    details: list[str] = []
    want_exit = expected.get("exit")
    if want_exit is not None and got_exit != int(want_exit):
        details.append(f"exit={got_exit} want {want_exit}")
    for want in outs:
        if want not in output:
            details.append(f"missing output substring: {want}")
    for want in errs:
        if want not in output:
            details.append(f"missing err substring: {want}")
    return not details, "; ".join(details)


def run_fixtures(fixdir: str) -> int:
    failures: list[str] = []
    fix_path = Path(fixdir)
    if not fix_path.is_dir():
        print(f"FAIL fixtures: directory not found: {fixdir}")
        return 1
    cases = sorted(p for p in fix_path.iterdir() if p.is_dir())
    if not cases:
        print(f"FAIL fixtures: no cases under {fixdir}")
        return 1
    matched = 0
    skipped = 0
    for case in cases:
        expect_file = case / ".expect"
        if not expect_file.exists():
            print(f"[SKIP] {case.name}: no .expect (not an artifact fixture)")
            skipped += 1
            continue
        lines = _expect_lines(expect_file)
        kind = lines[0] if lines else ""
        if kind == "migrate":
            print(f"[SKIP] {case.name}: migrate fixture (run via --migrate-fixtures)")
            skipped += 1
            continue
        if kind in ("flow", "gate", "next", "report", "cli", "conformance"):
            if kind == "flow":
                ok, detail = _run_flow_fixture(case)
            elif kind == "gate":
                ok, detail = _run_gate_fixture(case)
            elif kind == "next":
                ok, detail = _run_next_fixture(case)
            elif kind == "report":
                ok, detail = _run_report_fixture(case)
            elif kind == "cli":
                ok, detail = _run_cli_fixture(case)
            else:
                ok, detail = _run_conformance_fixture(case)
            print(f"[{'PASS' if ok else 'FAIL'}] fixture {case.name} (expect {kind}, got {kind})")
            if detail:
                print(f"       - {detail}")
            if ok:
                matched += 1
            else:
                failures.append(case.name)
            continue
        if kind not in ("pass", "fail"):
            print(f"[FAIL] fixture {case.name}: unknown .expect type {kind!r}")
            failures.append(case.name)
            continue
        want_errs = [e[len("err=") :] for e in lines[1:] if e.startswith("err=")]
        specs = case / "specs"
        errs: list[str] = []
        if specs.is_dir():
            for task_dir in sorted(p for p in specs.iterdir() if p.is_dir()):
                errs.extend(validate.validate(task_dir, case))
        passed = not errs
        missing = [w for w in want_errs if not any(w in e for e in errs)]
        ok = passed == (kind == "pass") and not missing
        print(f"[{'PASS' if ok else 'FAIL'}] fixture {case.name} (expect {kind}, got {'pass' if passed else 'fail'})")
        for e in errs:
            print(f"       - {e}")
        for w in missing:
            print(f"       - expected error substring not reported: {w}")
        if ok:
            matched += 1
        else:
            failures.append(case.name)
    if failures:
        print(f"FAIL fixtures: mismatched cases: {', '.join(failures)}")
        return 1
    print(
        f"PASS fixtures: {matched} artifact cases matched expectations "
        f"({skipped} non-artifact dir{'s' if skipped != 1 else ''} skipped)"
    )
    return 0


def run_migrate_fixtures(fixdir: str) -> int:
    failures: list[str] = []
    fix_path = Path(fixdir)
    if not fix_path.is_dir():
        print(f"FAIL migrate-fixtures: directory not found: {fixdir}")
        return 1
    cases = sorted(p for p in fix_path.iterdir() if p.is_dir())
    if not cases:
        print(f"FAIL migrate-fixtures: no cases under {fixdir}")
        return 1
    matched = 0
    for case in cases:
        expect_file = case / ".expect"
        if not expect_file.exists():
            print(f"[SKIP] {case.name}: no .expect")
            continue
        lines = _expect_lines(expect_file)
        if not lines or lines[0] != "migrate":
            print(f"[SKIP] {case.name}: not a migrate fixture")
            continue
        want_gates = set(
            g for g in next((e[len("gates=") :] for e in lines if e.startswith("gates=")), "").split(",") if g
        )
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / case.name
            shutil.copytree(case, work)
            specs = work / "specs"
            chains = sorted(p for p in specs.iterdir() if p.is_dir()) if specs.is_dir() else []
            actions = [a for td in chains for a in artifacts.migrate_chain(td)]
            got_gates = set(re.findall(r"GATE-NA\((\w+)\)", " ".join(actions)))
            errs = [e for td in chains for e in validate.validate(td, work)]
            rerun = [a for td in chains for a in artifacts.migrate_chain(td)]
        ok = got_gates == want_gates and not errs and not rerun
        print(
            f"[{'PASS' if ok else 'FAIL'}] migrate fixture {case.name} "
            f"(expect gates {sorted(want_gates) or '[]'}, got {sorted(got_gates) or '[]'})"
        )
        for a in actions:
            print(f"       - {a}")
        for e in errs:
            print(f"       - validation error after migration: {e}")
        if rerun:
            print(f"       - NOT idempotent: second pass still changed {len(rerun)} thing(s)")
        if ok:
            matched += 1
        else:
            failures.append(case.name)
    if failures:
        print(f"FAIL migrate-fixtures: mismatched cases: {', '.join(failures)}")
        return 1
    print(f"PASS migrate-fixtures: {matched} cases matched (gates declared + post-migration pass + idempotent)")
    return 0


def _run_validate(args: list[str]) -> int:
    all_errs: list[str] = []
    root = Path.cwd()
    for arg in args:
        d = Path(arg)
        if not d.is_dir():
            all_errs.append(f"{d}: directory not found")
            continue
        if (d / "spec.md").is_file() or (d / "intent.md").is_file():
            task_dirs = [d]
        else:
            task_dirs = sorted(p for p in d.iterdir() if p.is_dir())
        if not task_dirs:
            print(f"PASS {d}: no task artifacts (nothing to validate)")
            continue
        for td in task_dirs:
            errs = validate.validate(td, root)
            print(f"[{'PASS' if not errs else 'FAIL'}] {td.as_posix()}")
            all_errs.extend(errs)
    for e in all_errs:
        print(f"  - {e}")
    if all_errs:
        print("FAIL")
        return 1
    print("PASS")
    return 0


def main(argv: list[str]) -> int:
    if "--fixtures" in argv:
        i = argv.index("--fixtures")
        if i + 1 >= len(argv):
            print("usage: artifact-check.py --fixtures <dir>")
            return 1
        return run_fixtures(argv[i + 1])
    if "--migrate-fixtures" in argv:
        i = argv.index("--migrate-fixtures")
        if i + 1 >= len(argv):
            print("usage: artifact-check.py --migrate-fixtures <dir>")
            return 1
        return run_migrate_fixtures(argv[i + 1])
    if "--conformance" in argv:
        i = argv.index("--conformance")
        if i + 1 >= len(argv):
            print("usage: artifact-check.py --conformance <references_dir>")
            return 1
        return conformance.run(Path(argv[i + 1]))
    if "--flow" in argv:
        i = argv.index("--flow")
        if i + 1 >= len(argv):
            print("usage: artifact-check.py --flow <slug_dir>")
            return 1
        slug_dir = Path(argv[i + 1])
        try:
            proj = flow.project(slug_dir, Path.cwd())
        except flow.FlowConfigError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if proj is None:
            print("no artifacts found (no spec.md or intent.md to project)", file=sys.stderr)
            return 1
        print(flow.render_flow(proj))
        return proj.exit_code
    if "--next" in argv:
        i = argv.index("--next")
        if i + 1 >= len(argv):
            print("usage: artifact-check.py --next <slug_dir>")
            return 1
        slug_dir = Path(argv[i + 1])
        if artifacts.load_chain(slug_dir) is None:
            print("no artifacts found (no spec.md or intent.md to project)", file=sys.stderr)
        try:
            lines, code = flow.next_projection(slug_dir, Path.cwd())
        except flow.FlowConfigError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        for line in lines:
            print(line)
        return code
    if "--run-gate" in argv:
        i = argv.index("--run-gate")
        rest = argv[i + 1 :]
        if len(rest) < 3:
            print("usage: artifact-check.py --run-gate <slug_dir> <T-id> <gate>")
            return 2
        return gates.run_gate(Path(rest[0]), rest[1], rest[2], Path.cwd())
    if "--migrate" in argv:
        dry_run = "--dry-run" in argv
        dirs = [a for a in argv if a not in ("--migrate", "--dry-run")]
        if not dirs:
            print("usage: artifact-check.py --migrate <specs_dir>... [--dry-run]")
            return 1
        missing = [arg for arg in dirs if not Path(arg).is_dir()]
        if missing:
            for arg in missing:
                print(f"error: {arg}: directory not found", file=sys.stderr)
            return 1
        total: list[str] = []
        for arg in dirs:
            d = Path(arg)
            for td in sorted(p for p in d.iterdir() if p.is_dir()):
                total.extend(artifacts.migrate_chain(td, dry_run=dry_run))
        for a in total:
            print(f"  - {a}")
        if dry_run:
            print(f"DRY RUN: {len(total)} action(s), no files written")
        elif total:
            print(f"{len(total)} action(s) applied -- re-run artifact-check to validate")
        else:
            print("nothing to migrate (all chains already declare their GATE-NA usages)")
        return 0
    if not argv:
        print(
            "usage: artifact-check.py <specs_dir>... | --fixtures <dir> | --migrate <specs_dir>... [--dry-run] "
            "| --flow <slug_dir> | --next <slug_dir> | --run-gate <slug_dir> <T-id> <gate> "
            "| --conformance <references_dir>"
        )
        return 1
    return _run_validate(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
