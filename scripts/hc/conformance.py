#!/usr/bin/env python3
"""Structure conformance checks for references/ and SKILL.md."""

from __future__ import annotations

from pathlib import Path
import re
import tomllib
from typing import Any, cast

from hc import flow, grammar

CONFORMANCE_CHECKS = 7
REQUIRED_PROMPTS = (
    "stage-spec.md",
    "stage-plan.md",
    "stage-execute.md",
    "stage-review.md",
    "stage-close.md",
    "task.template.md",
    "role-explorer.md",
    "role-implementer.md",
    "role-reviewer.md",
    "project-analysis.md",
    "requirement-analysis.md",
)
STAGE_SECTIONS = ("Role", "Inputs", "Task", "Exit", "Output", "Limits")
TASK_SECTIONS = ("Task", "Inputs", "Verify", "Output", "Stop")
ROLE_SECTIONS = ("Role", "Profile", "Skills", "Rules", "Output Format", "Limits")
ANALYSIS_SECTIONS = ("Inputs", "Task", "Output")
REQUIRED_CAPABILITIES = (
    "read",
    "write",
    "edit",
    "glob",
    "grep",
    "run_command",
    "ask_user",
    "spawn_agent",
    "create_branch",
    "check_command",
    "find_skill",
    "web_search",
)
REQUIRED_TEMPLATES = ("spec.md", "plan.md", "tasks.md", "intent.md", "adr.md", "output-contract.md", "agents.md")
REQUIRED_PROFILES = ("full", "standard")


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _word_token(text: str, token: str) -> bool:
    pattern = rf"(?<![A-Za-z0-9_]){re.escape(token)}(?![A-Za-z0-9_])"
    return re.search(pattern, text) is not None


def _phrase_token(text: str, phrase: str) -> bool:
    words = [re.escape(w) for w in phrase.split()]
    pattern = r"(?<![A-Za-z0-9_])" + r"\s+".join(words) + r"(?![A-Za-z0-9_])"
    return re.search(pattern, text, re.IGNORECASE) is not None


def _has_section(text: str, name: str) -> bool:
    return re.search(rf"^## {re.escape(name)}\s*$", text, re.M) is not None


def _frontmatter_fields(text: str) -> set[str] | None:
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return None
    block = m.group(1)
    found: set[str] = set()
    for name in ("name", "version", "description"):
        if re.search(rf"^{name}:\s*\S+", block, re.M):
            found.add(name)
    return found


def _check_1(skill_md: Path) -> list[str]:
    text = _read(skill_md)
    if text is None:
        return [f"SKILL.md missing at {skill_md}"]
    count = len(text.splitlines())
    if count > 90:
        return [f"SKILL.md has {count} lines (limit 90)"]
    return []


def _check_2(refs_dir: Path) -> list[str]:
    path = refs_dir / "flow.toml"
    text = _read(path)
    if text is None:
        return ["flow.toml missing"]
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        return [f"flow.toml does not parse: {exc}"]
    errs: list[str] = []
    if raw.get("schema") != 2:
        errs.append(f"flow.toml schema must be 2 (got {raw.get('schema')!r})")
    profiles_raw = raw.get("profiles")
    nodes_raw = raw.get("nodes")
    if not isinstance(profiles_raw, dict) or not profiles_raw:
        errs.append("flow.toml has no [profiles]")
        profiles_raw = {}
    if not isinstance(nodes_raw, dict) or not nodes_raw:
        errs.append("flow.toml has no [nodes]")
        nodes_raw = {}
    profiles = cast(dict[str, Any], profiles_raw)
    nodes_table = cast(dict[str, Any], nodes_raw)
    for required_profile in REQUIRED_PROFILES:
        if required_profile not in profiles:
            errs.append(f"flow.toml missing required profile: {required_profile}")
    expected_predicates: set[tuple[str, str]] = set()
    all_profile_nodes: set[str] = set()
    signature_owner: dict[str, str] = {}
    for pname, pval in profiles.items():
        if not isinstance(pval, dict):
            errs.append(f"profiles.{pname} must be a table")
            continue
        pdata = cast(dict[str, Any], pval)
        signatures = pdata.get("signatures")
        if not isinstance(signatures, list) or not signatures:
            errs.append(f"profiles.{pname}.signatures must be a non-empty array")
        else:
            for sig in signatures:
                if not isinstance(sig, str) or sig not in grammar.PROFILE_SIGNATURES:
                    errs.append(f"profiles.{pname} has invalid signature {sig!r}")
                elif sig in signature_owner:
                    owner = signature_owner[sig]
                    if owner == pname:
                        errs.append(f"profiles.{pname}.signatures duplicates {sig!r}")
                    else:
                        errs.append(f"signature {sig!r} declared in multiple profiles: {owner}, {pname}")
                else:
                    signature_owner[sig] = pname
        pnodes = pdata.get("nodes")
        if not isinstance(pnodes, list) or not pnodes:
            errs.append(f"profiles.{pname}.nodes must be a non-empty array")
            continue
        seen_nodes: set[str] = set()
        for node in pnodes:
            if not isinstance(node, str):
                errs.append(f"profiles.{pname}.nodes contains non-string {node!r}")
                continue
            if node in seen_nodes:
                errs.append(f"profiles.{pname}.nodes duplicates {node!r}")
            seen_nodes.add(node)
            all_profile_nodes.add(node)
            expected_predicates.add((pname, node))
            if node not in nodes_table:
                errs.append(f"profiles.{pname}.nodes references missing [nodes.{node}]")
    for pname, expected_signature in (("full", "spec.md"), ("standard", "intent.md")):
        profile_data = profiles.get(pname)
        if isinstance(profile_data, dict):
            sigs = cast(dict[str, Any], profile_data).get("signatures")
            if sigs != [expected_signature]:
                errs.append(f'profiles.{pname}.signatures must be ["{expected_signature}"] (got {sigs!r})')
    for pname, expected_nodes in flow.PROFILE_NODE_ORDER.items():
        profile_data = profiles.get(pname)
        if isinstance(profile_data, dict):
            got_nodes = cast(dict[str, Any], profile_data).get("nodes")
            if isinstance(got_nodes, list) and got_nodes != list(expected_nodes):
                errs.append(f"profiles.{pname}.nodes must be ordered {list(expected_nodes)!r} (got {got_nodes!r})")
    refs_root = refs_dir.resolve()
    for node, nval in nodes_table.items():
        if not isinstance(nval, dict):
            errs.append(f"nodes.{node} must be a table")
            continue
        prompt = cast(dict[str, Any], nval).get("prompt")
        if not isinstance(prompt, str) or not prompt:
            errs.append(f"nodes.{node}.prompt is missing")
            continue
        prompt_path = Path(prompt)
        target = (refs_root / prompt_path).resolve()
        if prompt_path.is_absolute() or not target.is_relative_to(refs_root):
            errs.append(f"nodes.{node}.prompt must be a relative path inside references/: {prompt}")
            continue
        if not target.is_file():
            errs.append(f"nodes.{node}.prompt target does not exist: {prompt}")
    actual_predicates = set(flow.PREDICATES.keys())
    if expected_predicates != actual_predicates:
        missing = sorted(expected_predicates - actual_predicates)
        extra = sorted(actual_predicates - expected_predicates)
        if missing:
            errs.append(f"PREDICATES missing keys: {missing}")
        if extra:
            errs.append(f"PREDICATES has orphan keys: {extra}")
    table_keys = set(nodes_table.keys())
    if table_keys != all_profile_nodes:
        missing_nodes = sorted(all_profile_nodes - table_keys)
        orphan_nodes = sorted(table_keys - all_profile_nodes)
        if missing_nodes:
            errs.append(f"[nodes] missing profile nodes: {missing_nodes}")
        if orphan_nodes:
            errs.append(f"[nodes] has orphan entries: {orphan_nodes}")
    return errs


def _required_sections(filename: str) -> tuple[str, ...]:
    if filename.startswith("stage-"):
        return STAGE_SECTIONS
    if filename == "task.template.md":
        return TASK_SECTIONS
    if filename.startswith("role-"):
        return ROLE_SECTIONS
    if filename in ("project-analysis.md", "requirement-analysis.md"):
        return ANALYSIS_SECTIONS
    return ()


def _check_3(refs_dir: Path) -> list[str]:
    prompts_dir = refs_dir / "prompts"
    errs: list[str] = []
    for name in REQUIRED_PROMPTS:
        if not (prompts_dir / name).is_file():
            errs.append(f"prompts/{name} missing")
    if not prompts_dir.is_dir():
        return errs or ["prompts/ directory missing"]
    for path in sorted(prompts_dir.glob("*.md")):
        text = _read(path)
        if text is None:
            errs.append(f"cannot read prompts/{path.name}")
            continue
        fields = _frontmatter_fields(text)
        if fields is None:
            errs.append(f"prompts/{path.name} missing frontmatter")
        else:
            for required_field in ("name", "version", "description"):
                if required_field not in fields:
                    errs.append(f"prompts/{path.name} frontmatter missing {required_field}")
        clean = grammar.strip_code_and_comments(text)
        for section in _required_sections(path.name):
            if not _has_section(clean, section):
                errs.append(f"prompts/{path.name} missing section: ## {section}")
        if path.name == "task.template.md":
            for placeholder in ("{{task_id}}", "{{verify}}"):
                if placeholder not in text:
                    errs.append(f"prompts/{path.name} missing placeholder {placeholder}")
    return errs


def _check_4(refs_dir: Path, skill_md: Path) -> list[str]:
    section_char = "\u00a7"
    files: list[Path] = []
    if skill_md.exists():
        files.append(skill_md)
    files.extend(sorted(refs_dir.rglob("*.md")))
    scripts_dir = refs_dir.parent / "scripts"
    if scripts_dir.is_dir():
        files.extend(p for p in sorted(scripts_dir.rglob("*.py")) if "__pycache__" not in p.parts)
    errs: list[str] = []
    for path in files:
        text = _read(path)
        if text is None:
            errs.append(f"{path}: cannot read entry for section-sign check")
            continue
        count = text.count(section_char)
        if count:
            errs.append(f"{path}: contains section sign {count} time(s) (must be 0)")
    return errs


def _check_5(refs_dir: Path) -> list[str]:
    templates_dir = refs_dir / "templates"
    errs: list[str] = []
    for name in REQUIRED_TEMPLATES:
        if not (templates_dir / name).is_file():
            errs.append(f"templates/{name} missing")
    if not (refs_dir / "project-context.md").is_file():
        errs.append("project-context.md missing")
    return errs


def _check_6(refs_dir: Path) -> list[str]:
    errs: list[str] = []
    contract = _read(refs_dir / "contract.md")
    if contract is None:
        errs.append("contract.md missing")
    else:
        clean = grammar.strip_code_and_comments(contract)
        for capability in REQUIRED_CAPABILITIES:
            if not _word_token(clean, capability):
                errs.append(f"contract.md missing capability name: {capability}")
        if not re.search(r"^##\s+.*(?:degradation|降级)", clean, re.M | re.I):
            errs.append("contract.md missing degradation section")
    if (refs_dir / "adapters").exists():
        errs.append("references/adapters/ must not exist")
    return errs


def _check_7(refs_dir: Path, skill_md: Path) -> list[str]:
    errs: list[str] = []
    cond_text = _read(refs_dir / "conditional-skills.md")
    if cond_text is None:
        errs.append("conditional-skills.md missing")
    else:
        clean = grammar.strip_code_and_comments(cond_text)
        lines = [line.strip() for line in clean.splitlines()]
        header_index: int | None = None
        for idx, line in enumerate(lines):
            if re.match(r"^\|\s*Slot\s*\|\s*Event\s*\|\s*Query\s*\|$", line):
                header_index = idx
                break
        if header_index is None:
            errs.append("conditional-skills.md missing exact header: | Slot | Event | Query |")
        else:
            rows = 0
            idx = header_index + 2
            while idx < len(lines) and lines[idx].startswith("|"):
                data_line = lines[idx]
                cells = [c.strip() for c in data_line.strip("|").split("|")]
                if len(cells) != 3:
                    errs.append(f"conditional-skills.md row has {len(cells)} columns (expected 3): {data_line}")
                rows += 1
                idx += 1
            if rows == 0 or rows > 12:
                errs.append(f"conditional-skills.md has {rows} data rows (expected 1..12)")
    skill_text = _read(skill_md)
    if skill_text is not None:
        clean_skill = grammar.strip_code_and_comments(skill_text)
        if _phrase_token(clean_skill, "apply it as a discipline inline"):
            errs.append("SKILL.md contains forbidden phrase: apply it as a discipline inline")
    contract = _read(refs_dir / "contract.md")
    if contract is not None:
        clean_contract = grammar.strip_code_and_comments(contract)
        if _phrase_token(clean_contract, "static conditional-skill table"):
            errs.append("contract.md contains forbidden phrase: static conditional-skill table")
    return errs


def run(refs_dir: Path) -> int:
    skill_md = refs_dir.parent / "SKILL.md"
    checks: list[tuple[str, list[str]]] = [
        ("1 SKILL.md lines <= 90", _check_1(skill_md)),
        ("2 flow.toml structure + predicates", _check_2(refs_dir)),
        ("3 prompts frontmatter + sections", _check_3(refs_dir)),
        ("4 no section sign references", _check_4(refs_dir, skill_md)),
        ("5 templates complete", _check_5(refs_dir)),
        ("6 capability contract + no adapters", _check_6(refs_dir)),
        ("7 conditional-skills index + forbidden phrases", _check_7(refs_dir, skill_md)),
    ]
    failed = False
    for label, errs in checks:
        for err in errs:
            failed = True
            print(f"[FAIL] check {label}: {err}")
    if failed:
        return 1
    print(f"PASS conformance: {CONFORMANCE_CHECKS} checks")
    return 0
