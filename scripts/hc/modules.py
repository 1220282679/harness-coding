#!/usr/bin/env python3
"""Opt-in method modules: adr, cdd, bdd, tdd."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import re

from hc import artifacts, grammar, journal

ModuleFn = Callable[[artifacts.Chain, Path], list[str]]


def _adr(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    if not grammar.adr_links(chain.plan_text):
        return ["adr declared but plan links no ADR file"]
    return []


def _cdd(chain: artifacts.Chain, root: Path) -> list[str]:
    errs: list[str] = []
    if not chain.declares_journal:
        errs.append("cdd requires Evidence: journal")
    contract = chain.contract_header
    if not contract:
        errs.append("cdd declared but Contract: header missing")
        return errs
    contract_path = (root / contract).resolve()
    if Path(contract).is_absolute() or not contract_path.is_relative_to(root.resolve()):
        errs.append(f"Contract: path escapes repository root: {contract}")
        return errs
    if not contract_path.is_file():
        errs.append(f"contract file missing: {contract}")
        return errs
    contract_cmds = {
        task.tid: cmd.strip()
        for task in chain.tasks
        if task.checked and (cmd := grammar.verify_command(list(task.verify), "contract")) and cmd.strip()
    }
    if not contract_cmds:
        errs.append("cdd requires a checked task with a non-empty verify[contract]: command")
    if not chain.declares_journal:
        return errs
    records, _errors = journal.read_records(chain.evidence_path, expected_slug=chain.slug)
    contract_records = [r for r in records if r.slug == chain.slug and r.gate == "contract"]
    last = contract_records[-1] if contract_records else None
    if last is None or last.exit_code != 0 or contract_cmds.get(last.task) != last.cmd.strip():
        errs.append("contract gate not green (rerun a registered contract command on a checked task)")
    return errs


def _bdd(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    scenario_items = [
        (ac_id, body)
        for ac_id, body in chain.spec_acs.items()
        if (chain.ac_tags.get(ac_id) or "").strip().lower() == "scenario"
    ]
    if not scenario_items:
        return ["bdd declared but no [scenario] AC"]
    errs: list[str] = []
    for ac_id, body in scenario_items:
        lowered = body.lower()
        pos = 0
        ok = True
        for keyword in ("given", "when", "then"):
            match = re.search(rf"\b{keyword}\b", lowered[pos:])
            if match is None:
                ok = False
                break
            pos += match.end()
        if not ok:
            errs.append(f"{ac_id} [scenario] missing Given/When/Then")
    return errs


def _tdd(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    errs: list[str] = []
    if not chain.declares_journal:
        return ["tdd requires Evidence: journal"]
    records, _errors = journal.read_records(chain.evidence_path, expected_slug=chain.slug)
    checked_tasks = sorted((t for t in chain.tasks if t.checked), key=lambda t: int(t.tid[1:]))
    for task in checked_tasks:
        if any(reason.strip() for reason in task.tdd_na_reasons):
            continue
        cmd = grammar.verify_command(list(task.verify), "test")
        task_records = [r for r in journal.records_for(records, chain.slug, task.tid) if r.cmd.strip() == cmd]
        if not task_records:
            errs.append(f"tdd {task.tid} missing test gate record")
            continue
        first_green: int | None = None
        for idx, rec in enumerate(task_records):
            if rec.exit_code == 0:
                first_green = idx
                break
        if first_green is None:
            errs.append(f"tdd {task.tid} has no green test record")
        elif not any(r.exit_code != 0 for r in task_records[:first_green]):
            errs.append(f"tdd {task.tid} has no failing test record before green")
    return errs


MODULES: dict[str, ModuleFn] = {
    "adr": _adr,
    "cdd": _cdd,
    "bdd": _bdd,
    "tdd": _tdd,
}

if not set(MODULES) <= set(grammar.METHODS) - {"sdd"}:
    raise AssertionError("modules.MODULES must be a subset of grammar.METHODS minus sdd")


def module_errors(chain: artifacts.Chain, root: Path) -> list[str]:
    errs: list[str] = []
    for name in chain.methods:
        fn = MODULES.get(name)
        if fn is not None:
            errs.extend(fn(chain, root))
    return errs
