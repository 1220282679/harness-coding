#!/usr/bin/env python3
"""Full validation combiner: baseline artifacts + journal evidence + ADR links + modules."""

from __future__ import annotations

from pathlib import Path

from hc import artifacts, grammar, journal, modules

ADR_SECTIONS: tuple[str, ...] = ("Status", "Context", "Decision", "Consequences", "Reversal cost")


def evidence_errors(chain: artifacts.Chain, records: list[journal.Record] | None = None) -> list[str]:
    if not chain.declares_journal:
        return []
    errs: list[str] = []
    if records is None:
        records, journal_errs = journal.read_records(chain.evidence_path, expected_slug=chain.slug)
        errs.extend(journal_errs)
    checked_tasks = sorted((t for t in chain.tasks if t.checked), key=lambda t: int(t.tid[1:]))
    for task in checked_tasks:
        clauses = list(task.verify)
        exemptions = grammar.parse_gate_na(task.tail) if chain.strict_gates else []
        for gate in grammar.RUN_GATES if chain.strict_gates else ("test",):
            cmd = grammar.verify_command(clauses, gate)
            if gate != "test" and cmd is None:
                continue
            if gate in exemptions:
                errs.append(f"{task.tid} registers {gate} and also declares GATE-NA({gate})")
            if cmd is None or not cmd.strip():
                errs.append(f"{task.tid} is checked but registers no verify command for gate {gate}")
                continue
            task_records = journal.records_for(records, chain.slug, task.tid, gate)
            label = task.tid if gate == "test" else f"{task.tid} gate {gate}"
            if not task_records:
                errs.append(f"no journal evidence for {label}")
                continue
            last = task_records[-1]
            if last.cmd.strip() != cmd.strip():
                errs.append(f"{task.tid} verify command changed; rerun {gate} gate")
            if last.exit_code != 0:
                errs.append(f"last journal record failed for {label} (exit={last.exit_code})")
    return errs


def adr_link_errors(chain: artifacts.Chain, root: Path) -> list[str]:
    if not chain.plan_text:
        return []
    errs: list[str] = []
    root_resolved = root.resolve()
    for link in grammar.adr_links(chain.plan_text):
        if Path(link).is_absolute():
            errs.append(f"ADR link escapes repository root: {link}")
            continue
        path = (root / link).resolve()
        if not path.is_relative_to(root_resolved):
            errs.append(f"ADR link escapes repository root: {link}")
            continue
        if not path.is_file():
            errs.append(f"ADR file missing: {link}")
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            errs.append(f"ADR file missing: {link}")
            continue
        for name in ADR_SECTIONS:
            if not grammar.has_section(text, name):
                errs.append(f"ADR {link} missing section: {name}")
    return errs


def validate(slug_dir: Path, root: Path) -> list[str]:
    errs: list[str] = []
    name = slug_dir.resolve().name
    if not grammar.SLUG_RE.match(name):
        errs.append(f"{slug_dir.as_posix()}: slug '{name}' must be lowercase kebab-case")
    try:
        chain = artifacts.load_chain(slug_dir)
    except artifacts.ArtifactReadError as exc:
        errs.append(str(exc))
        return errs
    if chain is None:
        errs.append(f"{slug_dir.as_posix()}: no spec.md (full profile) or intent.md (standard profile) found")
        return errs
    errs.extend(artifacts.baseline_errors(chain))
    if chain.declares_journal:
        records, journal_errs = journal.read_records(chain.evidence_path, expected_slug=chain.slug)
        errs.extend(journal_errs)
        errs.extend(evidence_errors(chain, records))
    errs.extend(adr_link_errors(chain, root))
    errs.extend(modules.module_errors(chain, root))
    return errs
