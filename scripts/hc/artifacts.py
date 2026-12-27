#!/usr/bin/env python3
"""Artifact model and baseline validation rules (v2 behavior plus v3 grammar).

No journal access here: artifacts only reads markdown artifacts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile

from hc import grammar

TASK_EXCLUDED_SECTIONS = frozenset({"Deferred", "Review", "Intent Additions"})


@dataclass(frozen=True)
class Task:
    tid: str
    checked: bool
    ac_refs: tuple[str, ...]
    invalid_ac_refs: tuple[str, ...]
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
    spec_ac_duplicates: list[str] = field(default_factory=list)
    task_duplicates: list[str] = field(default_factory=list)

    @property
    def evidence_path(self) -> Path:
        return self.slug_dir / "evidence.jsonl"

    @property
    def declares_journal(self) -> bool:
        return self.profile == "full" and self.header_fields.get("Evidence", "") == "journal"

    @property
    def strict_gates(self) -> bool:
        return self.declares_journal and self.header_fields.get("Quality-Gates") == "strict"

    @property
    def methods(self) -> list[str]:
        if self.profile != "full":
            # standard intent.md declares no Method: modules; header validation
            # reports the unsupported header without cascading module errors.
            return ["sdd"]
        valid, _invalid = grammar.parse_methods(self.header_fields.get("Method", ""))
        return valid or ["sdd"]

    @property
    def contract_header(self) -> str:
        return self.header_fields.get("Contract", "")


class ArtifactReadError(RuntimeError):
    """A chain artifact exists but cannot be read (lock, permission, I/O error)."""


def _read(path: Path) -> str:
    if not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ArtifactReadError(f"cannot read {path.as_posix()}: {exc}") from exc


def _read_preserving_eol(path: Path) -> str:
    """Read text without newline translation; OSError propagates (migration must abort)."""
    if not path.is_file():
        return ""
    try:
        with path.open("r", encoding="utf-8", newline="") as fh:
            return fh.read()
    except UnicodeDecodeError as exc:
        raise OSError(f"invalid UTF-8: {exc}") from exc


def _write_preserving_eol(path: Path, text: str) -> None:
    target = path.resolve()
    if not target.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH):
        raise PermissionError(f"read-only file: {target}")
    # Preserve the existing write-access requirement when directory permissions
    # alone would allow replacing a file that the caller cannot write.
    with target.open("r+b"):
        pass
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=target.parent, delete=False) as fh:
            temporary = Path(fh.name)
            fh.write(text)
        shutil.copymode(target, temporary)
        os.replace(temporary, target)
    finally:
        if temporary is not None and temporary.exists():
            temporary.chmod(stat.S_IREAD | stat.S_IWRITE)
            temporary.unlink()


class MigrationError(RuntimeError):
    """A migration read or write failed; the chain must not be reported as migrated."""


def repository_root(task_dir: Path, *, fallback: Path) -> Path:
    resolved = task_dir.resolve()
    return resolved.parent.parent if resolved.parent.name == "specs" else fallback


def directory_precondition(path: Path) -> str | None:
    """Return the shared CLI path error for a missing path or a non-directory, else None."""
    if not path.exists():
        return f"task directory not found: {path.as_posix()}"
    if not path.is_dir():
        return f"not a directory: {path.as_posix()}"
    return None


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
        slug=slug_dir.resolve().name,
        profile=profile,
        spec_text=spec_text,
        intent_text=intent_text,
        plan_text=plan_text,
        tasks_text=tasks_text,
        review_text=review_text,
    )

    if profile == "full":
        ac_section = grammar.section(spec_text, "Acceptance Criteria")
        for m in grammar.AC_RE.finditer(ac_section):
            ac_id, tag, body = m.groups()
            if ac_id in chain.spec_acs and ac_id not in chain.spec_ac_duplicates:
                chain.spec_ac_duplicates.append(ac_id)
            chain.spec_acs[ac_id] = body.strip()
            chain.ac_tags[ac_id] = tag.strip() if tag else None

    body = grammar.without_sections(tasks_text, TASK_EXCLUDED_SECTIONS)
    seen_tids: set[str] = set()
    for line in body.splitlines():
        task_match = grammar.TASK_RE.match(line)
        if not task_match:
            continue
        checked_raw, tid, refs, tail = task_match.groups()
        if tid in seen_tids and tid not in chain.task_duplicates:
            chain.task_duplicates.append(tid)
        seen_tids.add(tid)
        ac_refs, invalid_ac_refs = grammar.parse_ac_refs(refs)
        chain.tasks.append(
            Task(
                tid=tid,
                checked=checked_raw.lower() == "x",
                ac_refs=tuple(ac_refs),
                invalid_ac_refs=tuple(invalid_ac_refs),
                tail=tail,
                verify=tuple(grammar.parse_verify_clauses(tail)),
                tdd_na_reasons=tuple(grammar.parse_tdd_na(tail)),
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
    return bool(grammar.field(chain.plan_text, "Approach"))


def required_field_errors(text: str, name: str, where: str) -> list[str]:
    """Require an active 'Name:' line with a non-empty value in the head region."""
    clean = grammar.strip_code_and_comments(text)
    head = grammar.head_region(clean)
    m = re.search(rf"^[ \t]*{re.escape(name)}:[ \t]*(.*)$", head, re.M)
    if m and m.group(1).strip():
        return []
    if m:
        return [f"{where}: empty '{name}:' value"]
    if re.search(rf"^[ \t]*{re.escape(name)}:", clean, re.M):
        return [f"{where}: '{name}:' must be above the first '##' heading"]
    return [f"{where}: missing '{name}:' line"]


def duplicate_field_errors(text: str, names: tuple[str, ...], where: str) -> list[str]:
    """Report active head-region 'Name:' fields that appear more than once."""
    seen: set[str] = set()
    duplicated: list[str] = []
    for name, _value in grammar.field_entries(text, names):
        if name in seen and name not in duplicated:
            duplicated.append(name)
        seen.add(name)
    return [f"{where}: duplicate header field '{name}:'" for name in duplicated]


def _review_errors(review_text: str, where: str) -> list[str]:
    errs: list[str] = []
    for section_name in grammar.duplicate_sections(review_text, ("Review",)):
        errs.append(f"{where}: duplicate '## {section_name}' section")
    body = grammar.section(review_text, "Review")
    seen_rids: set[str] = set()
    for line in body.splitlines():
        m = grammar.REVIEW_RE.match(line)
        if not m:
            if grammar.is_review_like(line):
                errs.append(
                    f"{where}: malformed review line (expected '- R<n> [open|<level>]' or '[resolved]'): {line.strip()}"
                )
            continue
        rid, tag, tail = m.groups()
        if rid in seen_rids:
            errs.append(f"{where}: duplicate review id {rid}")
        seen_rids.add(rid)
        parts = [p.strip().lower() for p in tag.split("|")]
        if len(parts) > 2:
            errs.append(
                f"{where}: {rid} review tag has extra parts (expected [open|<level>] or [resolved]): {tag.strip()!r}"
            )
            continue
        status = parts[0]
        level = parts[1] if len(parts) > 1 else None
        if status not in ("open", "resolved"):
            errs.append(f"{where}: {rid} unknown status '{status}' (use [open|<level>] or [resolved])")
            continue
        if status == "resolved" and level is not None:
            errs.append(f"{where}: {rid} resolved finding takes no level (use [resolved])")
            continue
        if status == "open" and level not in grammar.LEVELS:
            errs.append(f"{where}: {rid} open finding needs a level (blocker/major/minor)")
            continue
        if not tail.strip():
            errs.append(f"{where}: {rid} review entry has no finding text")
            continue
        if status == "open" and level in ("blocker", "major"):
            errs.append(
                f"{where}: {rid} open {level} finding -- closing is illegal; "
                "fix it and mark resolved, or record it in Deferred first"
            )
    return errs


def _gate_exemption_errors(task_text: str, decl_text: str, where: str, decl_where: str) -> list[str]:
    errs: list[str] = []
    for bad in grammar.malformed_gate_declarations(decl_text):
        errs.append(
            f"{decl_where}: malformed GATE-NA declaration (expected '- GATE-NA(<gate>): <reason and scope>'): {bad}"
        )
    declared: set[str] = set()
    for gate, reason in grammar.gate_declarations(decl_text):
        if gate in declared:
            errs.append(f"{decl_where}: duplicate GATE-NA({gate}) declaration")
        declared.add(gate)
        if gate not in grammar.EXEMPT_GATES:
            errs.append(f"{decl_where}: GATE-NA({gate}) -- unknown gate (use {'/'.join(grammar.EXEMPT_GATES)})")
        elif not reason:
            errs.append(f"{decl_where}: GATE-NA({gate}) declaration needs a reason and scope")
    used: set[str] = set()
    body = grammar.without_sections(task_text, TASK_EXCLUDED_SECTIONS)
    for line in body.splitlines():
        for bad in grammar.malformed_gate_na_clauses(line):
            errs.append(f"{where}: malformed GATE-NA clause (expected GATE-NA(<gate>)): {bad}")
        task_match = grammar.TASK_RE.match(line)
        tid = task_match.group(2) if task_match else None
        seen_gates: set[str] = set()
        for gate in grammar.parse_gate_na(line):
            if gate in seen_gates:
                suffix = f" on {tid}" if tid else ""
                errs.append(f"{where}: duplicate GATE-NA({gate}) clause{suffix}")
            seen_gates.add(gate)
            used.add(gate)
            if gate not in grammar.EXEMPT_GATES:
                errs.append(f"{where}: GATE-NA({gate}) -- unknown gate (use {'/'.join(grammar.EXEMPT_GATES)})")
            elif gate not in declared:
                errs.append(
                    f"{where}: uses GATE-NA({gate}) but spec/intent declares no matching "
                    "Gate exemptions entry (never skip a gate silently)"
                )
    for gate in sorted(g for g in declared - used if g in grammar.EXEMPT_GATES):
        errs.append(
            f"{decl_where}: GATE-NA({gate}) is declared but never used in a task clause (remove the unused exemption)"
        )
    return errs


def task_errors(chain: Chain, where: str) -> list[str]:
    errs: list[str] = []
    body = grammar.without_sections(chain.tasks_text, TASK_EXCLUDED_SECTIONS)
    for line in body.splitlines():
        if grammar.is_task_like(line) and not grammar.TASK_RE.match(line):
            errs.append(
                f"{where}: malformed task line (expected '- [x] T<n> (AC-x): <desc>; "
                f"verify: <cmd>') -- silently skipped otherwise: {line.strip()}"
            )
    for tid in chain.task_duplicates:
        errs.append(f"{where}: duplicate task id {tid}")
    covered: set[str] = set()
    for task in chain.tasks:
        if not grammar.task_description(task.tail):
            errs.append(f"{where}: {task.tid} has no description")
        for bad in task.invalid_ac_refs:
            errs.append(f"{where}: {task.tid} has invalid AC reference '{bad}' (expected AC-<n>)")
        if not task.ac_refs and not task.invalid_ac_refs:
            errs.append(f"{where}: {task.tid} references no AC")
        for ac in task.ac_refs:
            if chain.spec_acs and ac not in chain.spec_acs:
                errs.append(f"{where}: {task.tid} references unknown {ac}")
            covered.add(ac)
        outputs = grammar.output_clause_values(task.tail)
        if task.checked and not outputs:
            errs.append(f"{where}: {task.tid} is checked but has no 'Output:' (evidence must accompany the check)")
        if any(not output.strip() for output in outputs):
            if task.checked:
                errs.append(f"{where}: {task.tid} is checked but its 'Output:' evidence is empty")
            else:
                errs.append(f"{where}: {task.tid} has an empty 'Output:' clause")
    if chain.spec_acs and chain.tasks:
        for ac in sorted(set(chain.spec_acs) - covered):
            errs.append(f"{where}: {ac} is not covered by any task (AC<->T closure broken)")
    return errs


def gate_exemption_errors(chain: Chain) -> list[str]:
    w = chain.slug_dir.as_posix()
    if chain.profile == "full":
        owning_text, owning_where = chain.spec_text, f"{w}/spec.md"
        errs = _gate_exemption_errors(
            chain.tasks_text,
            grammar.section(chain.spec_text, "Gate Exemptions"),
            f"{w}/tasks.md",
            owning_where,
        )
    else:
        where = f"{w}/intent.md"
        owning_text, owning_where = chain.intent_text, where
        errs = _gate_exemption_errors(
            chain.intent_text,
            grammar.section(chain.intent_text, "Gate Exemptions"),
            where,
            where,
        )
    for section_name in grammar.duplicate_sections(owning_text, ("Gate Exemptions",)):
        errs.append(f"{owning_where}: duplicate '## {section_name}' section")
    return errs


def _acceptance_section_errors(chain: Chain) -> list[str]:
    if chain.profile != "full":
        return []
    w = chain.slug_dir.as_posix()
    errs: list[str] = []
    for section_name in grammar.duplicate_sections(chain.spec_text, ("Acceptance Criteria",)):
        errs.append(f"{w}/spec.md: duplicate '## {section_name}' section")
    if not grammar.has_section(chain.spec_text, "Acceptance Criteria"):
        return [*errs, f"{w}/spec.md: missing '## Acceptance Criteria' section"]
    ac_section = grammar.section(chain.spec_text, "Acceptance Criteria")
    for line in ac_section.splitlines():
        if grammar.AC_LIKE_RE.match(line) and not grammar.AC_RE.match(line):
            errs.append(
                f"{w}/spec.md: malformed acceptance criterion line (expected '- AC-<n>: <description>'): {line.strip()}"
            )
    if not chain.spec_acs:
        errs.append(f"{w}/spec.md: no acceptance criteria (AC-n) found")
    for ac_id, body in chain.spec_acs.items():
        if not body.strip():
            errs.append(f"{w}/spec.md: acceptance criterion {ac_id} has no description")
    for ac_id in chain.spec_ac_duplicates:
        errs.append(f"{w}/spec.md: duplicate acceptance criterion {ac_id}")
    return errs


def _header_field_errors(chain: Chain) -> list[str]:
    errs: list[str] = []
    w = chain.slug_dir.as_posix()
    owning_text = chain.spec_text if chain.profile == "full" else chain.intent_text
    entries = grammar.header_field_entries(owning_text)
    seen_fields: set[str] = set()
    duplicated_fields: list[str] = []
    for field_name, _value in entries:
        if field_name in seen_fields and field_name not in duplicated_fields:
            duplicated_fields.append(field_name)
        seen_fields.add(field_name)
    if chain.profile == "full":
        owning_where = f"{w}/spec.md"
        for field_name in grammar.misplaced_header_fields(chain.spec_text):
            errs.append(f"{owning_where}: header field '{field_name}:' after first '##' (move above the first heading)")
        for field_name in duplicated_fields:
            errs.append(f"{owning_where}: duplicate header field '{field_name}:'")
        errs.extend(duplicate_field_errors(chain.spec_text, ("Requirement",), owning_where))
        for field_name, value in entries:
            if field_name == "Method":
                if not value.strip():
                    errs.append(f"{owning_where}: empty 'Method:' value (omit the field for the default sdd)")
                    continue
                _valid, invalid_methods = grammar.parse_methods(value)
                for method in invalid_methods:
                    errs.append(f"{owning_where}: unknown Method: {method}")
            elif field_name == "Evidence" and value and value != "journal":
                errs.append(f"{owning_where}: unknown Evidence: {value} (supported: journal)")
            elif field_name == "Quality-Gates":
                if value != "strict":
                    errs.append(f"{owning_where}: unknown Quality-Gates: {value!r} (supported: strict)")
                elif not chain.declares_journal:
                    errs.append(f"{owning_where}: Quality-Gates: strict requires Evidence: journal")
    else:
        owning_where = f"{w}/intent.md"
        for field_name in grammar.misplaced_header_fields(chain.intent_text):
            errs.append(f"{owning_where}: header field '{field_name}:' after first '##' (move above the first heading)")
        for field_name in duplicated_fields:
            errs.append(f"{owning_where}: duplicate header field '{field_name}:'")
        errs.extend(duplicate_field_errors(chain.intent_text, ("Intent", "Verify"), owning_where))
        for field_name in ("Method", "Evidence", "Contract", "Quality-Gates"):
            if field_name in seen_fields:
                errs.append(f"{owning_where}: {field_name}: not supported in intent.md (requires spec.md)")
    return errs


def _assumption_errors(chain: Chain) -> tuple[list[str], bool]:
    errs: list[str] = []
    safety = False
    w = chain.slug_dir.as_posix()
    owning_where = f"{w}/{'spec.md' if chain.profile == 'full' else 'intent.md'}"
    seen_ids: set[str] = set()
    for line in chain.assumptions:
        parsed = grammar.parse_assumption(line)
        if parsed is None:
            errs.append(f"{owning_where}: malformed assumption line: {line}")
            continue
        status, risk, _text = parsed
        aid = grammar.assumption_id(line)
        if aid is not None:
            if aid in seen_ids:
                errs.append(f"{owning_where}: duplicate assumption id {aid}")
            else:
                seen_ids.add(aid)
        if status == "unconfirmed" and risk:
            safety = True
    return errs, safety


def verify_tag_errors(chain: Chain) -> list[str]:
    """Verify/Output/TDD-NA clause syntax errors; shared by draft and execute predicates."""
    errs: list[str] = []
    w = chain.slug_dir.as_posix()
    task_where = f"{w}/{'tasks.md' if chain.profile == 'full' else 'intent.md'}"
    seen_unknown: set[tuple[str, str]] = set()
    for task in chain.tasks:
        seen_tags: set[str | None] = set()
        for tag, _cmd in task.verify:
            if tag in seen_tags:
                if tag is None:
                    errs.append(f"{task_where}: duplicate verify: clause on {task.tid}")
                else:
                    errs.append(f"{task_where}: duplicate verify[{tag}] clause on {task.tid}")
            else:
                seen_tags.add(tag)
            if tag is not None and tag not in grammar.RUN_GATES and (task.tid, tag) not in seen_unknown:
                seen_unknown.add((task.tid, tag))
                errs.append(f"{task_where}: unknown verify gate '{tag}' on {task.tid}")
        outputs = grammar.output_clause_values(task.tail)
        if len(outputs) > 1:
            errs.append(f"{task_where}: duplicate Output: clause on {task.tid}")
        for bad in grammar.malformed_verify_clauses(task.tail):
            errs.append(
                f"{task_where}: malformed verify clause (expected verify: <cmd> or verify[<gate>]: <cmd>): {bad}"
            )
        for bad in grammar.malformed_tdd_na_clauses(task.tail):
            errs.append(f"{task_where}: malformed TDD-NA clause (expected TDD-NA(<reason>)): {bad}")
        reasons = grammar.parse_tdd_na(task.tail)
        if len(reasons) > 1:
            errs.append(f"{task_where}: duplicate TDD-NA clause on {task.tid}")
        for reason in reasons:
            if not reason.strip():
                errs.append(f"{task_where}: tdd {task.tid} exemption requires a reason")
    return errs


def _structural_field_errors(chain: Chain) -> tuple[list[str], bool]:
    errs = _header_field_errors(chain)
    assumption_errs, safety = _assumption_errors(chain)
    errs.extend(assumption_errs)
    errs.extend(verify_tag_errors(chain))
    return errs, safety


def field_errors(chain: Chain) -> list[str]:
    """Always-on header/assumption/verify-tag errors (no safety close blocker)."""
    errs, _safety = _structural_field_errors(chain)
    return errs


def draft_errors(chain: Chain) -> list[str]:
    """Structural errors that must be clean before leaving the draft node."""
    errs = _acceptance_section_errors(chain)
    errs.extend(field_errors(chain))
    return errs


def _header_errors(chain: Chain) -> list[str]:
    errs, safety = _structural_field_errors(chain)
    if safety:
        errs.append(safety_blocker())
    return errs


def baseline_errors(chain: Chain) -> list[str]:
    errs: list[str] = []
    w = chain.slug_dir.as_posix()
    if chain.profile == "full":
        errs.extend(required_field_errors(chain.spec_text, "Requirement", f"{w}/spec.md"))
        errs.extend(_acceptance_section_errors(chain))
        names = {p.name for p in chain.slug_dir.iterdir() if p.is_file()}
        for required in ("plan.md", "tasks.md"):
            if required not in names:
                errs.append(f"{w}: full profile requires {required}")
        if "plan.md" in names:
            errs.extend(required_field_errors(chain.plan_text, "Approach", f"{w}/plan.md"))
            errs.extend(duplicate_field_errors(chain.plan_text, ("Approach",), f"{w}/plan.md"))
        if "tasks.md" in names:
            where = f"{w}/tasks.md"
            errs.extend(task_errors(chain, where))
            if not chain.tasks:
                errs.append(f"{where}: no task lines found")
            errs.extend(_review_errors(chain.tasks_text, where))
            errs.extend(gate_exemption_errors(chain))
    else:
        where = f"{w}/intent.md"
        errs.extend(required_field_errors(chain.intent_text, "Intent", where))
        errs.extend(required_field_errors(chain.intent_text, "Verify", where))
        errs.extend(task_errors(chain, where))
        if not chain.tasks:
            errs.append(f"{where}: no task lines found")
        errs.extend(_review_errors(chain.intent_text, where))
        errs.extend(gate_exemption_errors(chain))
    aux_text = chain.tasks_text if chain.profile == "full" else chain.intent_text
    aux_where = f"{w}/{'tasks.md' if chain.profile == 'full' else 'intent.md'}"
    for section_name in grammar.duplicate_sections(aux_text, ("Deferred", "Intent Additions")):
        errs.append(f"{aux_where}: duplicate '## {section_name}' section")
    errs.extend(_header_errors(chain))
    return errs


MIGRATION_NOTE = (
    "legacy inline usage migrated by artifact-check --migrate; original rationale "
    "was not recorded at declaration time (chain closed before the pairing "
    "hardening, v2.2.7) -- declared as used, scope: chain-wide"
)


def undeclared_gate_uses(task_text: str, decl_text: str) -> tuple[set[str], set[str]]:
    declared = {gate for gate, _reason in grammar.gate_declarations(decl_text)}
    body = grammar.without_sections(task_text, TASK_EXCLUDED_SECTIONS)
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
    bounds = grammar.active_section_bounds(text, "Gate Exemptions")
    if bounds is None:
        suffix = "" if text.endswith(("\n", "\r")) else eol
        return text + suffix + eol + _exemption_section(gates, eol)
    _start_line, end_line = bounds
    lines = text.splitlines(keepends=True)
    decl_lines = [f"- GATE-NA({g}): {MIGRATION_NOTE}{eol}" for g in sorted(gates)]
    prefix = "".join(lines[:end_line])
    rest = "".join(lines[end_line:])
    if prefix and not prefix.endswith(("\n", "\r")):
        prefix += eol
    return prefix + "".join(decl_lines) + rest


def _skipped_line(d: Path, gate: str) -> str:
    return f"{d.as_posix()}: SKIPPED unknown gate GATE-NA({gate}) (cannot migrate; validator still errors)"


def _migrate_declarations(path: Path, text: str, gates: set[str], dry_run: bool) -> None:
    candidate = _add_declarations(text, gates)
    declared = {gate for gate, _ in grammar.gate_declarations(grammar.section(candidate, "Gate Exemptions"))}
    if not gates <= declared:
        raise MigrationError(f"{path.as_posix()}: new gate declarations would be inactive (check comments and fences)")
    if not dry_run:
        try:
            _write_preserving_eol(path, candidate)
        except OSError as exc:
            raise MigrationError(f"cannot write {path.as_posix()}: {exc}") from exc


def migrate_chain(d: Path, dry_run: bool = False) -> tuple[list[str], list[str]]:
    """Return (applied actions, skipped unknown-gate lines) for one chain.

    Raises MigrationError when a file cannot be read or written; a failed read
    never falls back to empty text (which would overwrite the chain).
    """
    actions: list[str] = []
    skipped: list[str] = []
    names = {p.name for p in d.iterdir() if p.is_file()}
    if "spec.md" in names:
        spec_path = d / "spec.md"
        try:
            spec = _read_preserving_eol(spec_path)
        except OSError as exc:
            raise MigrationError(f"cannot read {spec_path.as_posix()}: {exc}") from exc
        used: set[str] = set()
        unknown: set[str] = set()
        if "tasks.md" in names:
            tasks_path = d / "tasks.md"
            try:
                tasks = _read_preserving_eol(tasks_path)
            except OSError as exc:
                raise MigrationError(f"cannot read {tasks_path.as_posix()}: {exc}") from exc
            spec_used, spec_unknown = undeclared_gate_uses(tasks, grammar.section(spec, "Gate Exemptions"))
            used |= spec_used
            unknown |= spec_unknown
        if used:
            actions.append(f"{d.as_posix()}: spec declares {', '.join(f'GATE-NA({g})' for g in sorted(used))}")
        skipped.extend(_skipped_line(d, gate) for gate in sorted(unknown))
        if used:
            _migrate_declarations(spec_path, spec, used, dry_run)
    elif "intent.md" in names:
        path = d / "intent.md"
        try:
            text = _read_preserving_eol(path)
        except OSError as exc:
            raise MigrationError(f"cannot read {path.as_posix()}: {exc}") from exc
        used, unknown = undeclared_gate_uses(text, grammar.section(text, "Gate Exemptions"))
        if used:
            actions.append(f"{d.as_posix()}: intent declares {', '.join(f'GATE-NA({g})' for g in sorted(used))}")
        skipped.extend(_skipped_line(d, gate) for gate in sorted(unknown))
        if used:
            _migrate_declarations(path, text, used, dry_run)
    return actions, skipped
