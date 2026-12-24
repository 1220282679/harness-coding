#!/usr/bin/env python3
"""Artifact model and baseline validation rules (v2 behavior plus v3 grammar).

No journal access here: artifacts only reads markdown artifacts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from pathlib import Path

from hc import grammar


@dataclass(frozen=True)
class Task:
    tid: str
    checked: bool
    ac_refs: tuple[str, ...]
    tail: str
    verify: tuple[tuple[str | None, str], ...]
    tdd_na_reasons: tuple[str, ...]


@dataclass(frozen=True)
class ReviewItem:
    rid: str
    status: str
    level: str | None


@dataclass
class Chain:
    slug_dir: Path
    slug: str
    profile: str
    spec_text: str
    intent_text: str
    plan_text: str
    tasks_text: str
    review_text: str
    spec_acs: dict[str, str] = field(default_factory=dict)
    ac_tags: dict[str, str | None] = field(default_factory=dict)
    tasks: list[Task] = field(default_factory=list)
    review_items: list[ReviewItem] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    header_fields: dict[str, str] = field(default_factory=dict)

    @property
    def evidence_path(self) -> Path:
        return self.slug_dir / "evidence.jsonl"

    @property
    def declares_journal(self) -> bool:
        return self.profile == "full" and self.header_fields.get("Evidence", "") == "journal"

    @property
    def methods(self) -> list[str]:
        valid, _invalid = grammar.parse_methods(self.header_fields.get("Method", ""))
        return valid or ["sdd"]

    @property
    def contract_header(self) -> str:
        return self.header_fields.get("Contract", "")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def load_chain(slug_dir: Path) -> Chain | None:
    spec_path = slug_dir / "spec.md"
    intent_path = slug_dir / "intent.md"
    plan_path = slug_dir / "plan.md"
    tasks_path = slug_dir / "tasks.md"

    if spec_path.is_file():
        profile = "full"
        spec_text = _read(spec_path)
        intent_text = ""
        plan_text = _read(plan_path)
        tasks_text = _read(tasks_path)
        review_text = tasks_text
        owning = spec_text
    elif intent_path.is_file():
        profile = "standard"
        spec_text = ""
        intent_text = _read(intent_path)
        plan_text = ""
        tasks_text = intent_text
        review_text = intent_text
        owning = intent_text
    else:
        return None

    chain = Chain(
        slug_dir=slug_dir,
        slug=slug_dir.name,
        profile=profile,
        spec_text=spec_text,
        intent_text=intent_text,
        plan_text=plan_text,
        tasks_text=tasks_text,
        review_text=review_text,
    )

    if profile == "full":
        clean_spec = grammar.without_comments(spec_text)
        for m in grammar.AC_RE.finditer(clean_spec):
            ac_id, tag, body = m.groups()
            chain.spec_acs[ac_id] = body.strip()
            chain.ac_tags[ac_id] = tag.strip() if tag else None

    body = grammar.without_sections(tasks_text, {"Deferred", "Review", "Intent Additions"})
    for line in body.splitlines():
        task_match = grammar.TASK_RE.match(line)
        if not task_match:
            continue
        checked_raw, tid, refs, tail = task_match.groups()
        chain.tasks.append(
            Task(
                tid=tid,
                checked=checked_raw == "x",
                ac_refs=tuple(re.findall(r"AC-\d+", refs)),
                tail=tail,
                verify=tuple(grammar.parse_verify_clauses(tail)),
                tdd_na_reasons=tuple(grammar.TDD_NA_RE.findall(tail)),
            )
        )

    review_body = grammar.section(review_text, "Review")
    for line in review_body.splitlines():
        review_match = grammar.REVIEW_RE.match(line)
        if not review_match:
            continue
        rid, tag, _rest = review_match.groups()
        parts = [p.strip().lower() for p in tag.split("|")]
        status = parts[0]
        level = parts[1] if len(parts) > 1 else None
        chain.review_items.append(ReviewItem(rid=rid, status=status, level=level))

    chain.header_fields = grammar.header_fields(owning)
    chain.assumptions = grammar.assumption_block(owning)
    return chain


def safety_blocker() -> str:
    return "unconfirmed safety assumption blocks close"


def closing_blocker(rid: str, level: str) -> str:
    return f"closing is illegal: {rid} open {level}"


def validation_failed_text(count: int) -> str:
    return f"validation failed: {count} error(s)"


def open_blocking_items(chain: Chain) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for item in chain.review_items:
        if item.status == "open" and item.level in ("blocker", "major"):
            items.append((item.rid, item.level or ""))
    return items


def has_approach(chain: Chain) -> bool:
    return bool(re.search(r"^Approach\s*:", chain.plan_text, re.M))


def _review_errors(review_text: str, where: str) -> list[str]:
    errs: list[str] = []
    body = grammar.section(review_text, "Review")
    for line in body.splitlines():
        m = grammar.REVIEW_RE.match(line)
        if not m:
            continue
        rid, tag, _tail = m.groups()
        parts = [p.strip().lower() for p in tag.split("|")]
        status = parts[0]
        level = parts[1] if len(parts) > 1 else None
        if status not in ("open", "resolved"):
            errs.append(f"{where}: {rid} unknown status '{status}' (use [open|<level>] or [resolved])")
            continue
        if status == "open" and level not in grammar.LEVELS:
            errs.append(f"{where}: {rid} open finding needs a level (blocker/major/minor)")
            continue
        if status == "open" and level in ("blocker", "major"):
            errs.append(
                f"{where}: {rid} open {level} finding -- closing is illegal; "
                "fix it and mark resolved, or record it in Deferred first"
            )
    return errs


def _gate_exemption_errors(task_text: str, decl_text: str, where: str) -> list[str]:
    errs: list[str] = []
    declared = set(grammar.GATE_NA_RE.findall(grammar.without_comments(decl_text)))
    body = grammar.without_sections(grammar.without_comments(task_text), {"Deferred", "Review"})
    for line in body.splitlines():
        for gate in grammar.GATE_NA_RE.findall(line):
            if gate not in grammar.EXEMPT_GATES:
                errs.append(f"{where}: GATE-NA({gate}) -- unknown gate (use lint/format/type/test)")
            elif gate not in declared:
                errs.append(
                    f"{where}: uses GATE-NA({gate}) but spec/intent declares no matching "
                    "Gate exemptions entry (never skip a gate silently)"
                )
    return errs


def _task_errors(chain: Chain, where: str) -> list[str]:
    errs: list[str] = []
    body = grammar.without_sections(chain.tasks_text, {"Deferred", "Review", "Intent Additions"})
    for line in body.splitlines():
        if grammar.is_task_like(line) and not grammar.TASK_RE.match(line):
            errs.append(
                f"{where}: malformed task line (expected '- [x] T<n> (AC-x): <desc>; "
                f"verify: <cmd>') -- silently skipped otherwise: {line.strip()}"
            )
    covered: set[str] = set()
    for task in chain.tasks:
        if not task.ac_refs:
            errs.append(f"{where}: {task.tid} references no AC")
        for ac in task.ac_refs:
            if chain.spec_acs and ac not in chain.spec_acs:
                errs.append(f"{where}: {task.tid} references unknown {ac}")
            covered.add(ac)
        if task.checked and not grammar.OUTPUT_RE.search(task.tail):
            errs.append(f"{where}: {task.tid} is checked but has no 'Output:' (evidence must accompany the check)")
    if chain.spec_acs and chain.tasks:
        for ac in sorted(set(chain.spec_acs) - covered):
            errs.append(f"{where}: {ac} is not covered by any task (AC<->T closure broken)")
    return errs


def _header_errors(chain: Chain) -> list[str]:
    errs: list[str] = []
    w = chain.slug_dir.as_posix()
    if chain.profile == "full":
        owning_where = f"{w}/spec.md"
        for field_name in grammar.misplaced_header_fields(chain.spec_text):
            errs.append(f"{owning_where}: header field '{field_name}:' after first '##' (move above the first heading)")
        method_raw = chain.header_fields.get("Method", "")
        _valid, invalid_methods = grammar.parse_methods(method_raw)
        for value in invalid_methods:
            errs.append(f"{owning_where}: unknown Method: {value}")
        evidence_value = chain.header_fields.get("Evidence", "")
        if evidence_value and evidence_value != "journal":
            errs.append(f"{owning_where}: unknown Evidence: {evidence_value} (supported: journal)")
    else:
        owning_where = f"{w}/intent.md"
        for field_name in grammar.misplaced_header_fields(chain.intent_text):
            errs.append(f"{owning_where}: header field '{field_name}:' after first '##' (move above the first heading)")
        for field_name in ("Method", "Evidence", "Contract"):
            if field_name in chain.header_fields:
                errs.append(f"{owning_where}: {field_name}: not supported in intent.md (requires spec.md)")

    safety_reported = False
    for line in chain.assumptions:
        parsed = grammar.parse_assumption(line)
        if parsed is None:
            errs.append(f"{owning_where}: malformed assumption line: {line}")
            continue
        status, risk, _text = parsed
        if status == "unconfirmed" and risk and not safety_reported:
            errs.append(safety_blocker())
            safety_reported = True

    task_where = f"{w}/{'tasks.md' if chain.profile == 'full' else 'intent.md'}"
    seen_unknown: set[tuple[str, str]] = set()
    for task in chain.tasks:
        for tag, _cmd in task.verify:
            if tag is not None and tag not in grammar.RUN_GATES and (task.tid, tag) not in seen_unknown:
                seen_unknown.add((task.tid, tag))
                errs.append(f"{task_where}: unknown verify gate '{tag}' on {task.tid}")
    return errs


def baseline_errors(chain: Chain) -> list[str]:
    errs: list[str] = []
    w = chain.slug_dir.as_posix()
    if chain.profile == "full":
        spec = chain.spec_text
        if not re.search(r"^Requirement:", spec, re.M):
            errs.append(f"{w}/spec.md: missing 'Requirement:' line")
        if not chain.spec_acs:
            errs.append(f"{w}/spec.md: no acceptance criteria (AC-n) found")
        names = {p.name for p in chain.slug_dir.iterdir() if p.is_file()}
        for required in ("plan.md", "tasks.md"):
            if required not in names:
                errs.append(f"{w}: full channel requires {required}")
        if "tasks.md" in names:
            where = f"{w}/tasks.md"
            errs.extend(_task_errors(chain, where))
            if not chain.tasks:
                errs.append(f"{where}: no task lines found")
            errs.extend(_review_errors(chain.tasks_text, where))
            errs.extend(_gate_exemption_errors(chain.tasks_text, chain.spec_text, where))
    else:
        intent = chain.intent_text
        for field_name in ("Intent:", "Verify:"):
            if not re.search(rf"^{field_name}", intent, re.M):
                errs.append(f"{w}/intent.md: missing '{field_name}' line")
        where = f"{w}/intent.md"
        errs.extend(_task_errors(chain, where))
        errs.extend(_review_errors(intent, where))
        errs.extend(_gate_exemption_errors(intent, grammar.section(intent, "Gate Exemptions"), where))
    errs.extend(_header_errors(chain))
    return errs


MIGRATION_NOTE = (
    "legacy inline usage migrated by artifact-check --migrate; original rationale "
    "was not recorded at declaration time (chain closed before the pairing "
    "hardening, v2.2.7) -- declared as used, scope: chain-wide"
)


def undeclared_gate_uses(task_text: str, decl_text: str) -> tuple[set[str], set[str]]:
    declared = set(grammar.GATE_NA_RE.findall(grammar.without_comments(decl_text)))
    body = grammar.without_sections(grammar.without_comments(task_text), {"Deferred", "Review"})
    migratable: set[str] = set()
    unknown: set[str] = set()
    for gate in grammar.GATE_NA_RE.findall(body):
        if gate not in grammar.EXEMPT_GATES:
            unknown.add(gate)
        elif gate not in declared:
            migratable.add(gate)
    return migratable, unknown


def _exemption_section(gates: set[str], eol: str) -> str:
    lines = [
        "## Gate Exemptions",
        "<!-- a non-applicable gate must be declared here with a reason + scope, "
        "never skipped silently; artifact-check enforces the pairing -->",
    ]
    for gate in sorted(gates):
        lines.append(f"- GATE-NA({gate}): {MIGRATION_NOTE}")
    return eol.join(lines) + eol


def _add_declarations(text: str, gates: set[str]) -> str:
    eol = "\r\n" if "\r\n" in text else "\n"
    m = re.search(r"^## Gate Exemptions\s*$", text, re.M)
    if not m:
        suffix = "" if text.endswith("\n") else eol
        return text + suffix + eol + _exemption_section(gates, eol)
    lines = [f"- GATE-NA({g}): {MIGRATION_NOTE}" for g in sorted(gates)]
    rest_start = m.end()
    nxt = re.search(r"^## ", text[rest_start:], re.M)
    insert_at = rest_start + nxt.start() if nxt else len(text)
    prefix, rest = text[:insert_at], text[insert_at:]
    if not prefix.endswith("\n"):
        prefix += eol
    return prefix + eol.join(lines) + eol + rest


def migrate_chain(d: Path, dry_run: bool = False) -> list[str]:
    actions: list[str] = []
    used: set[str] = set()
    unknown: set[str] = set()
    names = {p.name for p in d.iterdir() if p.is_file()}
    if "intent.md" in names:
        path = d / "intent.md"
        text = path.read_text(encoding="utf-8")
        used, unknown = undeclared_gate_uses(text, grammar.section(text, "Gate Exemptions"))
        if used:
            actions.append(f"{d.as_posix()}: intent declares {', '.join(f'GATE-NA({g})' for g in sorted(used))}")
        for gate in sorted(unknown):
            actions.append(
                f"{d.as_posix()}: SKIPPED unknown gate GATE-NA({gate}) (cannot migrate; validator still errors)"
            )
        if used and not dry_run:
            path.write_text(_add_declarations(text, used), encoding="utf-8")
    elif "spec.md" in names:
        spec_path = d / "spec.md"
        spec = spec_path.read_text(encoding="utf-8")
        if "tasks.md" in names:
            tasks = (d / "tasks.md").read_text(encoding="utf-8")
            spec_used, spec_unknown = undeclared_gate_uses(tasks, spec)
            used |= spec_used
            unknown |= spec_unknown
        if used:
            actions.append(f"{d.as_posix()}: spec declares {', '.join(f'GATE-NA({g})' for g in sorted(used))}")
        for gate in sorted(unknown):
            actions.append(
                f"{d.as_posix()}: SKIPPED unknown gate GATE-NA({gate}) (cannot migrate; validator still errors)"
            )
        if used and not dry_run:
            spec_path.write_text(_add_declarations(spec, used), encoding="utf-8")
    return actions
