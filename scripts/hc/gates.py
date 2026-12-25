#!/usr/bin/env python3
"""Gate runner: execute a registered verify command and append evidence."""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
from typing import Any, cast

from hc import artifacts, grammar, journal

TIMEOUT_SECONDS = 600


def _git_head(root: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _kill_tree(proc: subprocess.Popen[bytes]) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
            check=False,
        )
        return
    killpg = cast(Any, getattr(os, "killpg", None))
    getpgid = cast(Any, getattr(os, "getpgid", None))
    sigkill = cast(int, getattr(signal, "SIGKILL", signal.SIGTERM))
    if killpg is not None and getpgid is not None:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            killpg(getpgid(proc.pid), sigkill)


def _run_command(cmd: str, root: Path) -> tuple[int, str]:
    kwargs: dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    else:
        kwargs["start_new_session"] = True
    proc: subprocess.Popen[bytes] = subprocess.Popen(
        cmd,
        shell=True,
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        **kwargs,
    )
    timed_out = False
    try:
        out_bytes, _ = proc.communicate(timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_tree(proc)
        try:
            out_bytes, _ = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            out_bytes = b""
    decoded = out_bytes.decode("utf-8", errors="replace")
    if timed_out:
        return 124, decoded
    code = proc.returncode if proc.returncode is not None else 1
    return code, decoded


def _rel_journal(path: Path) -> str:
    try:
        rel = os.path.relpath(path.resolve(), Path.cwd().resolve())
    except ValueError:
        rel = path.as_posix()
    return rel.replace("\\", "/")


def run_gate(slug_dir: Path, task_id: str, gate: str, root: Path | None = None) -> int:
    if gate not in grammar.RUN_GATES:
        print(f"unknown gate '{gate}'", file=sys.stderr)
        return 2
    precondition = artifacts.directory_precondition(slug_dir)
    if precondition is not None:
        print(precondition, file=sys.stderr)
        return 2
    try:
        chain = artifacts.load_chain(slug_dir)
    except artifacts.ArtifactReadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if chain is None:
        print(f"no artifacts found (no spec.md or intent.md): {slug_dir}", file=sys.stderr)
        return 2
    if chain.profile != "full" or not chain.declares_journal:
        print("run-gate requires full form with Evidence: journal", file=sys.stderr)
        return 2
    if gate == "contract" and not chain.contract_header:
        print("run-gate contract requires Contract: header", file=sys.stderr)
        return 2
    task = next((t for t in chain.tasks if t.tid == task_id), None)
    if task is None:
        print(f"no task '{task_id}' in tasks.md", file=sys.stderr)
        return 2
    cmd = grammar.verify_command(list(task.verify), gate)
    if cmd is None or not cmd.strip():
        print(f"no verify registered for gate '{gate}' on {task_id}", file=sys.stderr)
        return 2
    work_root = root if root is not None else Path.cwd()
    try:
        exit_code, decoded = _run_command(cmd, work_root)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"error: cannot run verify command: {exc}", file=sys.stderr)
        return 2
    out_sha = hashlib.sha256(decoded.encode("utf-8")).hexdigest()
    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    head = _git_head(work_root)
    try:
        journal.append_record(
            chain.evidence_path,
            ts=ts,
            slug=chain.slug,
            task=task_id,
            gate=gate,
            cmd=cmd,
            exit_code=exit_code,
            out_sha=out_sha,
            head=head,
        )
    except OSError as exc:
        print(f"error: cannot append journal record: {exc}", file=sys.stderr)
        return 1
    rel = _rel_journal(chain.evidence_path)
    print(f"run-gate: {task_id} {gate} exit={exit_code} out_sha={out_sha[:12]} journal={rel}")
    if exit_code == 0:
        return 0
    return 1
