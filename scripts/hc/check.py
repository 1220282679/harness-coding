#!/usr/bin/env python3
"""CLI for artifact-check: validation, fixtures, flow, gates, conformance."""

from __future__ import annotations

from collections.abc import Iterator
import contextlib
import io
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile

from hc import artifacts, conformance, flow, gates, report, validate

ROOT = Path(__file__).resolve().parent.parent.parent


def _infer_root(task_dir: Path) -> Path:
    """Repository root for a task directory: <repo>/specs/<slug> -> <repo>; else cwd."""
    return artifacts.repository_root(task_dir, fallback=Path.cwd())


@contextlib.contextmanager
def _readonly_file(path: Path) -> Iterator[None]:
    """Make a file unwritable for the duration of a CLI fixture run."""
    mode = path.stat().st_mode
    os.chmod(path, stat.S_IREAD)
    try:
        yield
    finally:
        os.chmod(path, mode)


@contextlib.contextmanager
def _unreadable_file(path: Path) -> Iterator[None]:
    """Make a file unreadable for the duration of a CLI fixture run (POSIX chmod / Windows lock)."""
    if sys.platform == "win32":
        import msvcrt

        handle = path.open("r+b")
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            handle.close()
    else:
        mode = path.stat().st_mode
        os.chmod(path, 0)
        try:
            yield
        finally:
            os.chmod(path, mode)


USAGE = (
    "usage: artifact-check.py <specs_dir>... | --fixtures <dir> | --migrate <specs_dir>... [--dry-run] "
    "| --flow <slug_dir> | --require-close <slug_dir> | --next <slug_dir> | --run-gate <slug_dir> <T-id> <gate> "
    "| --conformance <references_dir> | --migrate-fixtures <dir>"
)


def _usage_error(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _eol_style(data: bytes) -> str:
    crlf = data.count(b"\r\n")
    lf = data.count(b"\n") - crlf
    if crlf and lf:
        return "mixed"
    if crlf:
        return "crlf"
    return "lf"


def _expect_lines(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]


def _parse_expect(
    case: Path, allowed_keys: set[str]
) -> tuple[dict[str, str], list[str], list[str], list[str], list[str], list[str]]:
    """Parse a kind-headed .expect file strictly.

    Returns (kv, out_substrings, err_substrings, not_out_substrings,
    not_err_substrings, errors). Unknown keys, unrecognized lines, duplicate
    single-valued keys, and empty repeatable assertions are errors. Repeatable
    out=/err=/not_out=/not_err= keys are recognized regardless of spaces around
    '=' so an assertion can never land in the ignored single-valued map.
    not_out= asserts against stdout and not_err= against stderr; runners allow
    only the keys listed in their allowed set and apply each to its own stream.
    """
    try:
        lines = _expect_lines(case / ".expect")
    except OSError as exc:
        return {}, [], [], [], [], [f"cannot read .expect: {exc}"]
    expected: dict[str, str] = {}
    outs: list[str] = []
    errs: list[str] = []
    not_outs: list[str] = []
    not_errs: list[str] = []
    errors: list[str] = []
    if not lines:
        return expected, outs, errs, not_outs, not_errs, ["empty .expect file"]
    allowed = ", ".join(sorted(allowed_keys)) or "none"
    for line in lines[1:]:
        if "=" not in line:
            errors.append(f"unrecognized .expect line: {line!r}")
            continue
        raw_key, raw_value = line.split("=", 1)
        key = raw_key.strip()
        value = raw_value.strip()
        if not key:
            errors.append(f"unrecognized .expect line: {line!r}")
            continue
        if key in ("out", "err", "not_out", "not_err"):
            if key not in allowed_keys:
                errors.append(f"unknown .expect key '{key}' (allowed: {allowed})")
            elif not value:
                errors.append(f"empty '{key}=' assertion (a non-empty substring is required)")
            elif key == "out":
                outs.append(value)
            elif key == "err":
                errs.append(value)
            elif key == "not_out":
                not_outs.append(value)
            else:
                not_errs.append(value)
            continue
        if key not in allowed_keys:
            errors.append(f"unknown .expect key '{key}' (allowed: {allowed})")
        elif key in expected:
            errors.append(f"duplicate .expect key '{key}'")
        else:
            expected[key] = value
    return expected, outs, errs, not_outs, not_errs, errors


def _int_value(expected: dict[str, str], key: str, errors: list[str]) -> int | None:
    raw = expected.get(key)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        errors.append(f"invalid .expect value for '{key}': {raw!r} (expected an integer)")
        return None


def _run_flow_fixture(case: Path) -> tuple[bool, str]:
    expected, _outs, want_errs, _not_outs, _not_errs, parse_errors = _parse_expect(
        case, {"profile", "node", "next", "suggest", "prompt", "exit", "err"}
    )
    want_exit = _int_value(expected, "exit", parse_errors)
    if parse_errors:
        return False, "; ".join(parse_errors)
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
        except (flow.FlowConfigError, artifacts.ArtifactReadError) as exc:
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
                if want_exit is not None and got_exit != want_exit:
                    details.append(f"exit={got_exit} want {want_exit}")
            elif actual.get(key) != want:
                details.append(f"{key}={actual.get(key)} want {want}")
        for want in want_errs:
            if want not in err_pool:
                details.append(f"missing error substring: {want} (got {err_pool!r})")
        return not details, "; ".join(details)


def _run_gate_fixture(case: Path) -> tuple[bool, str]:
    expected, _outs, want_errs, _not_outs, _not_errs, parse_errors = _parse_expect(
        case, {"task", "gate", "exit", "records", "err"}
    )
    if not expected.get("task"):
        parse_errors.append("missing required .expect key 'task'")
    if not expected.get("gate"):
        parse_errors.append("missing required .expect key 'gate'")
    want_exit = _int_value(expected, "exit", parse_errors)
    want_records = _int_value(expected, "records", parse_errors)
    if parse_errors:
        return False, "; ".join(parse_errors)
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
        if want_exit is not None and got_exit != want_exit:
            details.append(f"exit={got_exit} want {want_exit}")
        if want_records is not None and records != want_records:
            details.append(f"records={records} want {want_records}")
        output = out_buf.getvalue() + err_buf.getvalue()
        for want in want_errs:
            if want not in output:
                details.append(f"missing output substring: {want}")
        return not details, "; ".join(details)


def _slug_dir(work: Path) -> Path | None:
    specs = work / "specs"
    slug_dirs = sorted(p for p in specs.iterdir() if p.is_dir()) if specs.is_dir() else []
    return slug_dirs[0] if slug_dirs else None


def _run_next_fixture(case: Path) -> tuple[bool, str]:
    expected, _outs, _errs, _not_outs, _not_errs, parse_errors = _parse_expect(
        case, {"task", "verify", "open_blocking", "exit"}
    )
    want_exit = _int_value(expected, "exit", parse_errors)
    if parse_errors:
        return False, "; ".join(parse_errors)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        slug_dir = _slug_dir(work)
        if slug_dir is None:
            return False, "next fixture has no specs/<slug> directory"
        cfg_path = work / "references" / "flow.toml"
        try:
            cfg = flow.load_flow(work / "references") if cfg_path.is_file() else None
            lines, got_exit = flow.next_projection(slug_dir, work, cfg)
        except flow.FlowConfigError:
            lines = ["task: none", "verify: none", "open_blocking: 0"]
            got_exit = 1
        except artifacts.ArtifactReadError as exc:
            return False, f"cannot project unreadable chain: {exc}"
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
            if want_exit is not None and got_exit != want_exit:
                details.append(f"exit={got_exit} want {want_exit}")
        elif actual.get(key) != want:
            details.append(f"{key}={actual.get(key)!r} want {want!r}")
    return not details, "; ".join(details)


def _run_report_fixture(case: Path) -> tuple[bool, str]:
    expected, outs, errs, not_outs, not_errs, parse_errors = _parse_expect(
        case, {"exit", "out", "err", "not_out", "not_err", "nogit", "unreadable"}
    )
    want_exit = _int_value(expected, "exit", parse_errors)
    nogit = expected.get("nogit")
    if nogit is not None and nogit not in ("0", "1"):
        parse_errors.append(f"invalid .expect value for 'nogit': {nogit!r} (expected '0' or '1')")
    if parse_errors:
        return False, "; ".join(parse_errors)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        slug_dir = _slug_dir(work)
        if slug_dir is None:
            return False, "report fixture has no specs/<slug> directory"
        unreadable_path: Path | None = None
        unreadable_rel = expected.get("unreadable")
        if unreadable_rel:
            candidate = (work / unreadable_rel).resolve()
            if not candidate.is_relative_to(work.resolve()) or not candidate.is_file():
                return False, f"invalid unreadable= target: {unreadable_rel!r}"
            unreadable_path = candidate
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        old_ceiling = os.environ.get("GIT_CEILING_DIRECTORIES")
        old_path = os.environ.get("PATH")
        os.environ["GIT_CEILING_DIRECTORIES"] = str(work.parent)
        if nogit == "1":
            os.environ["PATH"] = ""
        crash: str | None = None
        try:
            with contextlib.ExitStack() as stack:
                if unreadable_path is not None:
                    stack.enter_context(_unreadable_file(unreadable_path))
                with (
                    contextlib.chdir(work),
                    contextlib.redirect_stdout(out_buf),
                    contextlib.redirect_stderr(err_buf),
                ):
                    try:
                        got_exit = report.main([str(slug_dir)])
                    except Exception as exc:  # fixture reports crashes as failures, never aborts the suite
                        crash = f"{type(exc).__name__}: {exc}"
                        got_exit = -1
        finally:
            if old_ceiling is None:
                os.environ.pop("GIT_CEILING_DIRECTORIES", None)
            else:
                os.environ["GIT_CEILING_DIRECTORIES"] = old_ceiling
            if old_path is None:
                os.environ.pop("PATH", None)
            else:
                os.environ["PATH"] = old_path
        output = out_buf.getvalue()
        err_output = err_buf.getvalue()
    details: list[str] = []
    if crash is not None:
        details.append(f"report raised {crash}")
    if want_exit is not None and got_exit != want_exit:
        details.append(f"exit={got_exit} want {want_exit}")
    for want in outs:
        if want not in output:
            details.append(f"missing output substring: {want}")
    for want in errs:
        if want not in err_output:
            details.append(f"missing err substring: {want} (stderr={err_output!r})")
    for unwanted in not_outs:
        if unwanted in output:
            details.append(f"unexpected output substring: {unwanted}")
    for unwanted in not_errs:
        if unwanted in err_output:
            details.append(f"unexpected err substring: {unwanted}")
    return not details, "; ".join(details)


def _run_predicate_fixture(case: Path) -> tuple[bool, str]:
    expected, _outs, want_errs, _not_outs, not_errs, parse_errors = _parse_expect(case, {"node", "err", "not_err"})
    if "node" not in expected:
        parse_errors.append("missing required .expect key 'node'")
    if parse_errors:
        return False, "; ".join(parse_errors)
    node = expected["node"]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        slug_dir = _slug_dir(work)
        if slug_dir is None:
            return False, "predicate fixture has no specs/<slug> directory"
        try:
            chain = artifacts.load_chain(slug_dir)
        except artifacts.ArtifactReadError as exc:
            return False, str(exc)
        if chain is None:
            return False, "predicate fixture has no chain artifacts"
        try:
            cfg_path = work / "references" / "flow.toml"
            cfg = flow.load_flow(work / "references") if cfg_path.is_file() else flow.load_flow()
        except flow.FlowConfigError as exc:
            return False, f"flow config error: {exc}"
        profile_name = flow.infer_profile(cfg, slug_dir)
        if profile_name is None:
            return False, "predicate fixture profile could not be inferred"
        predicate = flow.PREDICATES.get((profile_name, node))
        if predicate is None:
            return False, f"no {profile_name} predicate for node {node!r}"
        errs = predicate(chain, work)
    details: list[str] = []
    for want in want_errs:
        if not any(want in err for err in errs):
            details.append(f"missing error substring: {want} (errors={errs!r})")
    for unwanted in not_errs:
        if any(unwanted in err for err in errs):
            details.append(f"unexpected error substring: {unwanted}")
    return not details, "; ".join(details)


def _snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def _run_cli_fixture(case: Path) -> tuple[bool, str]:
    expected, outs, errs, not_outs, not_errs, parse_errors = _parse_expect(
        case,
        {"args", "exit", "out", "err", "not_out", "not_err", "unchanged", "cwd", "readonly", "unreadable"},
    )
    want_exit = _int_value(expected, "exit", parse_errors)
    want_unchanged = expected.get("unchanged")
    if want_unchanged is not None and want_unchanged not in ("0", "1"):
        parse_errors.append(f"invalid .expect value for 'unchanged': {want_unchanged!r} (expected '0' or '1')")
    if "args" not in expected:
        parse_errors.append("missing required .expect key 'args'")
    if parse_errors:
        return False, "; ".join(parse_errors)
    args = shlex.split(expected.get("args", ""))
    if not args:
        return False, "cli fixture has empty args="
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        shutil.copytree(case, work)
        work_root = work.resolve()
        run_cwd = work
        cwd_value = expected.get("cwd")
        if cwd_value:
            candidate = (work / cwd_value).resolve()
            if not candidate.is_relative_to(work_root) or not candidate.is_dir():
                return False, f"invalid cwd= value: {cwd_value!r}"
            run_cwd = candidate
        guards: list[contextlib.AbstractContextManager[None]] = []
        for key, factory in (("readonly", _readonly_file), ("unreadable", _unreadable_file)):
            rel = expected.get(key)
            if not rel:
                continue
            target = (work / rel).resolve()
            if not target.is_relative_to(work_root) or not target.is_file():
                return False, f"invalid {key}= target: {rel!r}"
            guards.append(factory(target))
        before = _snapshot(work) if expected.get("unchanged") == "1" else None
        script = ROOT / "scripts" / "artifact-check.py"
        with contextlib.ExitStack() as stack:
            for guard in guards:
                stack.enter_context(guard)
            proc = subprocess.run(
                [sys.executable, str(script), *args],
                cwd=run_cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        changed = before is not None and _snapshot(work) != before
    details: list[str] = []
    if want_exit is not None and proc.returncode != want_exit:
        details.append(f"exit={proc.returncode} want {want_exit}")
    if changed:
        details.append("files changed although unchanged=1 was expected")
    for want in outs:
        if want not in proc.stdout:
            details.append(f"missing stdout substring: {want} (stdout={proc.stdout!r})")
    for want in errs:
        if want not in proc.stderr:
            details.append(f"missing stderr substring: {want} (stderr={proc.stderr!r})")
    for unwanted in not_outs:
        if unwanted in proc.stdout:
            details.append(f"unexpected stdout substring: {unwanted}")
    for unwanted in not_errs:
        if unwanted in proc.stderr:
            details.append(f"unexpected stderr substring: {unwanted}")
    return not details, "; ".join(details)


def _run_conformance_fixture(case: Path) -> tuple[bool, str]:
    expected, outs, errs, _not_outs, _not_errs, parse_errors = _parse_expect(case, {"exit", "out", "err"})
    want_exit = _int_value(expected, "exit", parse_errors)
    if parse_errors:
        return False, "; ".join(parse_errors)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / case.name
        work.mkdir(parents=True)
        shutil.copytree(ROOT / "references", work / "references")
        shutil.copytree(ROOT / "scripts", work / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(ROOT / "SKILL.md", work / "SKILL.md")
        for top in ("references", "scripts"):
            overlay = case / top
            if overlay.is_dir():
                for src in sorted(overlay.rglob("*")):
                    if src.is_file():
                        dst = work / top / src.relative_to(overlay)
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src, dst)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            got_exit = conformance.run(work / "references")
        output = buf.getvalue()
    details: list[str] = []
    if want_exit is not None and got_exit != want_exit:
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
        if not expect_file.is_file():
            if expect_file.exists() or (case / "specs").is_dir():
                print(f"[FAIL] fixture {case.name}: missing or unreadable .expect file")
                failures.append(case.name)
            else:
                print(f"[SKIP] {case.name}: no .expect (not an artifact fixture)")
                skipped += 1
            continue
        try:
            lines = _expect_lines(expect_file)
        except OSError as exc:
            print(f"[FAIL] fixture {case.name}: cannot read .expect: {exc}")
            failures.append(case.name)
            continue
        kind = lines[0] if lines else ""
        if kind == "migrate":
            print(f"[SKIP] {case.name}: migrate fixture (run via --migrate-fixtures)")
            skipped += 1
            continue
        if kind in ("flow", "gate", "next", "report", "cli", "conformance", "predicate"):
            try:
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
                elif kind == "predicate":
                    ok, detail = _run_predicate_fixture(case)
                else:
                    ok, detail = _run_conformance_fixture(case)
            except Exception as exc:  # per-case isolation: one crashing fixture never aborts the suite
                ok, detail = False, f"runner raised {type(exc).__name__}: {exc}"
            print(f"[{'PASS' if ok else 'FAIL'}] fixture {case.name} ({kind})")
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
        allowed = {"err", "not_err"} if kind == "fail" else set()
        _expected, _outs, want_errs, _not_outs, not_errs, parse_errors = _parse_expect(case, allowed)
        if parse_errors:
            print(f"[FAIL] fixture {case.name}: malformed .expect: {'; '.join(parse_errors)}")
            failures.append(case.name)
            continue
        specs = case / "specs"
        slug_dirs = sorted(p for p in specs.iterdir() if p.is_dir()) if specs.is_dir() else []
        if not slug_dirs:
            print(f"[FAIL] fixture {case.name}: missing specs/<slug> directory")
            failures.append(case.name)
            continue
        errs: list[str] = []
        try:
            for task_dir in slug_dirs:
                errs.extend(validate.validate(task_dir, case))
        except Exception as exc:  # per-case isolation for the pass/fail validation path too
            errs = [f"runner raised {type(exc).__name__}: {exc}"]
        passed = not errs
        missing = [w for w in want_errs if not any(w in e for e in errs)]
        unexpected = [w for w in not_errs if any(w in e for e in errs)]
        ok = passed == (kind == "pass") and not missing and not unexpected
        print(f"[{'PASS' if ok else 'FAIL'}] fixture {case.name} (expect {kind}, got {'pass' if passed else 'fail'})")
        for e in errs:
            print(f"       - {e}")
        for w in missing:
            print(f"       - expected error substring not reported: {w}")
        for w in unexpected:
            print(f"       - unexpected error substring reported: {w}")
        if ok:
            matched += 1
        else:
            failures.append(case.name)
    if failures:
        print(f"FAIL fixtures: mismatched cases: {', '.join(failures)}")
        return 1
    if matched == 0:
        print(f"FAIL fixtures: no artifact fixture cases matched under {fixdir}")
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
        if not expect_file.is_file():
            print(f"[FAIL] migrate fixture {case.name}: missing or unreadable .expect file")
            failures.append(case.name)
            continue
        try:
            lines = _expect_lines(expect_file)
        except OSError as exc:
            print(f"[FAIL] migrate fixture {case.name}: cannot read .expect: {exc}")
            failures.append(case.name)
            continue
        if not lines or lines[0] != "migrate":
            print(f"[FAIL] migrate fixture {case.name}: .expect must start with 'migrate'")
            failures.append(case.name)
            continue
        want_gates: set[str] | None = None
        want_eol: str | None = None
        want_pass = False
        parse_errors: list[str] = []
        for line in lines[1:]:
            if line == "pass":
                if want_pass:
                    parse_errors.append("duplicate 'pass' line")
                want_pass = True
            elif line.startswith("gates="):
                if want_gates is not None:
                    parse_errors.append("duplicate 'gates=' line")
                else:
                    want_gates = {g for g in line[len("gates=") :].split(",") if g}
            elif line.startswith("eol="):
                if want_eol is not None:
                    parse_errors.append("duplicate 'eol=' line")
                else:
                    eol_val = line[len("eol=") :]
                    if eol_val not in ("lf", "crlf"):
                        parse_errors.append(f"invalid eol= value {eol_val!r} (expected 'lf' or 'crlf')")
                    else:
                        want_eol = eol_val
            else:
                parse_errors.append(f"unknown migrate .expect line: {line!r}")
        if want_gates is None:
            parse_errors.append("missing 'gates=' line")
        if not want_pass:
            parse_errors.append("missing 'pass' line")
        if parse_errors:
            print(f"[FAIL] migrate fixture {case.name}: malformed .expect: {'; '.join(parse_errors)}")
            failures.append(case.name)
            continue
        case_specs = case / "specs"
        if not case_specs.is_dir() or not any(p.is_dir() for p in case_specs.iterdir()):
            print(f"[FAIL] migrate fixture {case.name}: missing specs/<slug> directory")
            failures.append(case.name)
            continue
        expected_gates = want_gates if want_gates is not None else set()
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / case.name
            shutil.copytree(case, work)
            specs = work / "specs"
            chains = sorted(p for p in specs.iterdir() if p.is_dir()) if specs.is_dir() else []
            before_eol = (
                {p.relative_to(work): _eol_style(p.read_bytes()) for p in specs.rglob("*") if p.is_file()}
                if specs.is_dir()
                else {}
            )
            migrate_error: str | None = None
            actions: list[str] = []
            skipped: list[str] = []
            got_gates: set[str] = set()
            errs: list[str] = []
            rerun: list[str] = []
            eol_errors: list[str] = []
            try:
                first_pass = [artifacts.migrate_chain(td) for td in chains]
                actions = [a for acts, _skips in first_pass for a in acts]
                skipped = [s for _acts, skips in first_pass for s in skips]
                got_gates = set(re.findall(r"GATE-NA\((\w+)\)", " ".join(actions)))
                errs = [e for td in chains for e in validate.validate(td, work)]
                second_pass = [artifacts.migrate_chain(td) for td in chains]
                rerun = [a for acts, _skips in second_pass for a in acts]
                if specs.is_dir():
                    for fpath in sorted(p for p in specs.rglob("*") if p.is_file()):
                        rel = fpath.relative_to(work)
                        after = _eol_style(fpath.read_bytes())
                        before = before_eol.get(rel)
                        if before is not None and after != before:
                            eol_errors.append(f"{rel.as_posix()}: EOL changed from {before} to {after}")
                        if want_eol is not None and after != want_eol:
                            eol_errors.append(f"{rel.as_posix()}: EOL is {after}, expected {want_eol}")
            except artifacts.MigrationError as exc:
                migrate_error = str(exc)
            except Exception as exc:  # per-case isolation: unexpected crashes report as a failed case
                migrate_error = f"{type(exc).__name__}: {exc}"
        ok = (
            got_gates == expected_gates
            and not errs
            and not rerun
            and not skipped
            and not eol_errors
            and migrate_error is None
        )
        print(
            f"[{'PASS' if ok else 'FAIL'}] migrate fixture {case.name} "
            f"(expect gates {sorted(expected_gates) or '[]'}, got {sorted(got_gates) or '[]'})"
        )
        if migrate_error is not None:
            print(f"       - migration raised MigrationError: {migrate_error}")
        for a in actions:
            print(f"       - {a}")
        for s in skipped:
            print(f"       - cannot migrate: {s}")
        for e in errs:
            print(f"       - validation error after migration: {e}")
        if rerun:
            print(f"       - NOT idempotent: second pass still changed {len(rerun)} thing(s)")
        for e in eol_errors:
            print(f"       - EOL check failed: {e}")
        if ok:
            matched += 1
        else:
            failures.append(case.name)
    if failures:
        print(f"FAIL migrate-fixtures: mismatched cases: {', '.join(failures)}")
        return 1
    if matched == 0:
        print(f"FAIL migrate-fixtures: no migrate fixture cases matched under {fixdir}")
        return 1
    print(f"PASS migrate-fixtures: {matched} cases matched (gates declared + post-migration pass + idempotent)")
    return 0


def _run_validate(args: list[str]) -> int:
    all_errs: list[str] = []
    path_errors: list[str] = []
    for arg in args:
        d = Path(arg)
        precondition = artifacts.directory_precondition(d)
        if precondition is not None:
            path_errors.append(precondition)
            continue
        if (d / "spec.md").is_file() or (d / "intent.md").is_file():
            task_dirs = [d]
        else:
            task_dirs = sorted(
                p for p in d.iterdir() if p.is_dir() and ((p / "spec.md").is_file() or (p / "intent.md").is_file())
            )
        if not task_dirs:
            all_errs.append(f"{d}: no task artifacts found (expected spec.md/intent.md or slug subdirectories)")
            continue
        for td in task_dirs:
            errs = validate.validate(td, _infer_root(td))
            print(f"[{'PASS' if not errs else 'FAIL'}] {td.as_posix()}")
            all_errs.extend(errs)
    for e in all_errs:
        print(f"  - {e}")
    if path_errors:
        for e in path_errors:
            print(f"error: {e}", file=sys.stderr)
        return 1
    if all_errs:
        print("FAIL")
        return 1
    print("PASS")
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        print(USAGE, file=sys.stderr)
        return 2
    mode = argv[0]
    rest = argv[1:]
    if mode == "--fixtures":
        if len(rest) != 1:
            return _usage_error("--fixtures expects exactly one directory")
        return run_fixtures(rest[0])
    if mode == "--migrate-fixtures":
        if len(rest) != 1:
            return _usage_error("--migrate-fixtures expects exactly one directory")
        return run_migrate_fixtures(rest[0])
    if mode == "--conformance":
        if len(rest) != 1:
            return _usage_error("--conformance expects exactly one references directory")
        return conformance.run(Path(rest[0]))
    if mode in ("--flow", "--require-close"):
        if len(rest) != 1:
            return _usage_error(f"{mode} expects exactly one slug directory")
        slug_dir = Path(rest[0])
        precondition = artifacts.directory_precondition(slug_dir)
        if precondition is not None:
            print(f"error: {precondition}", file=sys.stderr)
            return 1
        try:
            proj = flow.project(slug_dir, _infer_root(slug_dir))
        except (flow.FlowConfigError, artifacts.ArtifactReadError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if proj is None:
            print("no artifacts found (no spec.md or intent.md to project)", file=sys.stderr)
            return 1
        print(flow.render_flow(proj))
        if mode == "--require-close" and proj.node != "close":
            return 1
        return proj.exit_code
    if mode == "--next":
        if len(rest) != 1:
            return _usage_error("--next expects exactly one slug directory")
        slug_dir = Path(rest[0])
        precondition = artifacts.directory_precondition(slug_dir)
        if precondition is not None:
            print(f"error: {precondition}", file=sys.stderr)
            return 1
        try:
            if artifacts.load_chain(slug_dir) is None:
                print("no artifacts found (no spec.md or intent.md to project)", file=sys.stderr)
            lines, code = flow.next_projection(slug_dir, _infer_root(slug_dir))
        except (flow.FlowConfigError, artifacts.ArtifactReadError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        for line in lines:
            print(line)
        return code
    if mode == "--run-gate":
        if len(rest) != 3:
            return _usage_error("--run-gate expects <slug_dir> <T-id> <gate>")
        slug_dir = Path(rest[0])
        return gates.run_gate(slug_dir, rest[1], rest[2], _infer_root(slug_dir))
    if mode == "--migrate":
        dry_run = False
        dirs: list[str] = []
        for arg in rest:
            if arg == "--dry-run":
                dry_run = True
            elif arg.startswith("-"):
                return _usage_error(f"unknown option: {arg}")
            else:
                dirs.append(arg)
        if not dirs:
            return _usage_error("--migrate expects at least one specs directory")
        chain_dirs: list[Path] = []
        errors: list[str] = []
        for arg in dirs:
            d = Path(arg)
            precondition = artifacts.directory_precondition(d)
            if precondition is not None:
                errors.append(precondition)
                continue
            if (d / "spec.md").is_file() or (d / "intent.md").is_file():
                chain_dirs.append(d)
                continue
            found = [
                p
                for p in sorted(d.iterdir())
                if p.is_dir() and ((p / "spec.md").is_file() or (p / "intent.md").is_file())
            ]
            if not found:
                errors.append(f"{arg}: no chains found (expected spec.md/intent.md or slug subdirectories)")
            chain_dirs.extend(found)
        if errors:
            for err in errors:
                print(f"error: {err}", file=sys.stderr)
            return 1
        total: list[str] = []
        skipped: list[str] = []
        try:
            for td in chain_dirs:
                actions, skips = artifacts.migrate_chain(td, dry_run=dry_run)
                total.extend(actions)
                skipped.extend(skips)
        except artifacts.MigrationError as exc:
            for a in total:
                print(f"  - {a}")
            print(f"error: {exc}", file=sys.stderr)
            return 1
        for a in total:
            print(f"  - {a}")
        for s in skipped:
            print(f"  - {s}")
        if dry_run:
            suffix = f"; {len(skipped)} skipped" if skipped else ""
            print(f"DRY RUN: {len(total)} action(s), no files written{suffix}")
        elif total:
            print(f"{len(total)} action(s) applied -- re-run artifact-check to validate")
        elif not skipped:
            print("nothing to migrate (all chains already declare their GATE-NA usages)")
        if skipped:
            print(
                f"error: {len(skipped)} GATE-NA use(s) cannot be migrated (unknown gate); "
                "fix the tasks before validating",
                file=sys.stderr,
            )
            return 1
        return 0
    if mode.startswith("-"):
        return _usage_error(f"unknown option: {mode}")
    for arg in argv:
        if arg.startswith("-"):
            return _usage_error(f"unknown option: {arg}")
    return _run_validate(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
