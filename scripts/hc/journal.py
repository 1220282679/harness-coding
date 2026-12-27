#!/usr/bin/env python3
"""Evidence journal: JSONL read with schema validation and append."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
from typing import Any, cast

from hc import grammar


def _valid_ts(value: str) -> bool:
    """Shape plus real calendar/time check (rejects 2026-13-45T99:99:99Z)."""
    if not grammar.TS_RE.match(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


@dataclass(frozen=True)
class Record:
    line: int
    ts: str
    slug: str
    task: str
    gate: str
    cmd: str
    exit_code: int
    out_sha: str
    head: str


def _parse_line(obj: object, line_no: int, expected_slug: str | None) -> tuple[Record | None, list[str]]:
    prefix = f"evidence.jsonl line {line_no}: "
    errs: list[str] = []
    if not isinstance(obj, dict):
        return None, [prefix + "expected a JSON object"]
    data = cast(dict[str, Any], obj)
    values: dict[str, Any] = {}
    failed_fields = False
    for name, _typ in grammar.JOURNAL_REQUIRED_FIELDS:
        if name not in data:
            errs.append(prefix + f"missing field '{name}'")
            failed_fields = True
            continue
        val = data[name]
        if name == "exit":
            if isinstance(val, bool) or not isinstance(val, int):
                errs.append(prefix + "invalid exit code")
                failed_fields = True
                continue
            values[name] = val
            continue
        if not isinstance(val, str):
            errs.append(prefix + f"invalid field '{name}'")
            failed_fields = True
            continue
        if name == "ts":
            if not _valid_ts(val):
                errs.append(prefix + "invalid ts")
                failed_fields = True
                continue
        elif name == "task":
            if not grammar.TASK_ID_RE.match(val):
                errs.append(prefix + "invalid task")
                failed_fields = True
                continue
        elif name == "out_sha":
            if not grammar.SHA256_RE.match(val):
                errs.append(prefix + "invalid out_sha")
                failed_fields = True
                continue
        elif name == "gate":
            if val not in grammar.RUN_GATES:
                errs.append(prefix + f"unknown gate '{val}'")
                failed_fields = True
                continue
        elif name == "cmd":
            if not val.strip():
                errs.append(prefix + "invalid field 'cmd'")
                failed_fields = True
                continue
        elif name == "head":
            if val and not grammar.HEAD_RE.match(val):
                errs.append(prefix + "invalid head")
                failed_fields = True
                continue
        elif name == "slug" and not val:
            errs.append(prefix + "invalid field 'slug'")
            failed_fields = True
            continue
        values[name] = val
    if failed_fields:
        return None, errs
    slug = cast(str, values["slug"])
    if expected_slug is not None and slug != expected_slug:
        return None, [*errs, prefix + f"slug mismatch (expected {expected_slug})"]
    record = Record(
        line=line_no,
        ts=cast(str, values["ts"]),
        slug=slug,
        task=cast(str, values["task"]),
        gate=cast(str, values["gate"]),
        cmd=cast(str, values["cmd"]),
        exit_code=cast(int, values["exit"]),
        out_sha=cast(str, values["out_sha"]),
        head=cast(str, values["head"]),
    )
    return record, errs


def read_records(path: Path, expected_slug: str | None = None) -> tuple[list[Record], list[str]]:
    records: list[Record] = []
    errors: list[str] = []
    if not path.exists():
        return records, errors
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return records, [f"{path.name} cannot be read: {exc}"]
    for line_no, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            errors.append(f"evidence.jsonl line {line_no}: invalid JSON")
            continue
        record, line_errs = _parse_line(obj, line_no, expected_slug)
        errors.extend(line_errs)
        if record is not None:
            records.append(record)
    return records, errors


def append_record(
    path: Path,
    *,
    ts: str,
    slug: str,
    task: str,
    gate: str,
    cmd: str,
    exit_code: int,
    out_sha: str,
    head: str,
) -> None:
    payload = {
        "ts": ts,
        "slug": slug,
        "task": task,
        "gate": gate,
        "cmd": cmd,
        "exit": exit_code,
        "out_sha": out_sha,
        "head": head,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    with path.open("a+b") as fh:
        size = fh.seek(0, 2)
        separator = b""
        if size:
            fh.seek(-1, 2)
            if fh.read(1) not in (b"\r", b"\n"):
                separator = b"\n"
        fh.write(separator + (line + "\n").encode("utf-8"))


def records_for(records: list[Record], slug: str, task: str, gate: str = "test") -> list[Record]:
    return [r for r in records if r.slug == slug and r.task == task and r.gate == gate]
