#!/usr/bin/env python3
"""Flow projection: flow.toml driven profile inference and node progress."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import tomllib
from typing import Any, cast

from hc import artifacts, grammar, validate

REF_DIR = Path(__file__).resolve().parent.parent.parent / "references"


@dataclass(frozen=True)
class Profile:
    name: str
    signatures: tuple[str, ...]
    nodes: tuple[str, ...]


@dataclass(frozen=True)
class FlowConfig:
    profiles: dict[str, Profile]
    prompts: dict[str, str]


class FlowConfigError(RuntimeError):
    """flow.toml is missing, unreadable, or malformed."""


PROFILE_NODE_ORDER: dict[str, tuple[str, ...]] = {
    "full": ("draft", "plan", "execute", "review", "close"),
    "standard": ("draft", "execute", "review", "close"),
}


@dataclass
class Projection:
    profile: str
    node: str
    next_task: str
    blockers: list[str]
    suggestions: list[str]
    exit_code: int
    summary: str | None = None
    prompt: str | None = None


Predicate = Callable[[artifacts.Chain, Path], list[str]]


def load_flow(refs_dir: Path = REF_DIR) -> FlowConfig:
    path = refs_dir / "flow.toml"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        raw: object = tomllib.loads(text)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise FlowConfigError(f"cannot load {path.name}: {exc}") from exc
    if not isinstance(raw, dict):
        raise FlowConfigError("flow.toml root must be a table")
    raw_table = cast(dict[str, Any], raw)
    schema = raw_table.get("schema")
    if schema != 2:
        raise FlowConfigError(f"flow.toml schema must be 2 (got {schema!r})")
    profiles_raw = raw_table.get("profiles", {})
    nodes_raw = raw_table.get("nodes", {})
    if not isinstance(profiles_raw, dict) or not isinstance(nodes_raw, dict):
        raise FlowConfigError("flow.toml profiles and nodes must be tables")
    profiles: dict[str, Profile] = {}
    for name, value in cast(dict[str, Any], profiles_raw).items():
        if not isinstance(value, dict):
            raise FlowConfigError(f"flow.toml profiles.{name} must be a table")
        data = cast(dict[str, Any], value)
        sigs_raw = data.get("signatures", [])
        nodes_list_raw = data.get("nodes", [])
        if not isinstance(sigs_raw, list) or not sigs_raw or not all(isinstance(sig, str) for sig in sigs_raw):
            raise FlowConfigError(f"flow.toml profiles.{name}.signatures must be a non-empty string array")
        if (
            not isinstance(nodes_list_raw, list)
            or not nodes_list_raw
            or not all(isinstance(node, str) for node in nodes_list_raw)
        ):
            raise FlowConfigError(f"flow.toml profiles.{name}.nodes must be a non-empty string array")
        for node in cast(list[str], nodes_list_raw):
            if (name, node) not in PREDICATES:
                raise FlowConfigError(
                    f"flow.toml profiles.{name}.nodes references unknown node {node!r} (no predicate)"
                )
        profiles[name] = Profile(
            name=name,
            signatures=tuple(cast(list[str], sigs_raw)),
            nodes=tuple(cast(list[str], nodes_list_raw)),
        )
    for required in ("full", "standard"):
        if required not in profiles:
            raise FlowConfigError(f"flow.toml missing required profile: {required}")
    for name, expected_signature in (("full", "spec.md"), ("standard", "intent.md")):
        sigs = profiles[name].signatures
        if sigs != (expected_signature,):
            raise FlowConfigError(
                f'flow.toml profiles.{name}.signatures must be ["{expected_signature}"] (got {list(sigs)!r})'
            )
    for name, expected_nodes in PROFILE_NODE_ORDER.items():
        nodes = profiles[name].nodes
        if nodes != expected_nodes:
            raise FlowConfigError(
                f"flow.toml profiles.{name}.nodes must be ordered {list(expected_nodes)!r} (got {list(nodes)!r})"
            )
    prompts: dict[str, str] = {}
    for name, value in cast(dict[str, Any], nodes_raw).items():
        if not isinstance(value, dict):
            raise FlowConfigError(f"flow.toml nodes.{name} must be a table")
        data = cast(dict[str, Any], value)
        prompt = data.get("prompt", "")
        if not isinstance(prompt, str):
            raise FlowConfigError(f"flow.toml nodes.{name}.prompt must be a string")
        prompts[name] = prompt
    return FlowConfig(profiles=profiles, prompts=prompts)


def infer_profile(config: FlowConfig, slug_dir: Path) -> str | None:
    """Match signatures in canonical order (spec.md first), never flow.toml order."""
    for signature in grammar.PROFILE_SIGNATURES:
        if not (slug_dir / signature).is_file():
            continue
        for name, profile in config.profiles.items():
            if signature in profile.signatures:
                return name
    return None


def _full_draft(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    where = f"{chain.slug_dir.as_posix()}/spec.md"
    errs = artifacts.required_field_errors(chain.spec_text, "Requirement", where)
    errs.extend(artifacts.draft_errors(chain))
    return errs


def _full_plan(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    plan_where = f"{chain.slug_dir.as_posix()}/plan.md"
    tasks_where = f"{chain.slug_dir.as_posix()}/tasks.md"
    plan_exists = (chain.slug_dir / "plan.md").is_file()
    tasks_exists = (chain.slug_dir / "tasks.md").is_file()
    if not plan_exists:
        if chain.tasks:
            return [f"{plan_where}: missing before execute"]
        return [f"{plan_where}: missing"]
    errs = artifacts.required_field_errors(chain.plan_text, "Approach", plan_where)
    errs.extend(artifacts.duplicate_field_errors(chain.plan_text, ("Approach",), plan_where))
    if not tasks_exists:
        errs.append(f"{tasks_where}: missing")
    elif not chain.tasks:
        errs.append(f"{tasks_where}: has no task lines")
    return errs


def _full_execute(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    where = f"{chain.slug_dir.as_posix()}/tasks.md"
    errs = artifacts.task_errors(chain, where)
    errs.extend(artifacts.verify_tag_errors(chain))
    errs.extend(artifacts.gate_exemption_errors(chain))
    if chain.declares_journal:
        errs.extend(validate.evidence_errors(chain))
    return errs


def _standard_draft(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    where = f"{chain.slug_dir.as_posix()}/intent.md"
    errs = artifacts.required_field_errors(chain.intent_text, "Intent", where)
    errs.extend(artifacts.required_field_errors(chain.intent_text, "Verify", where))
    errs.extend(artifacts.field_errors(chain))
    return errs


def _standard_execute(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    where = f"{chain.slug_dir.as_posix()}/intent.md"
    errs = artifacts.task_errors(chain, where)
    if not chain.tasks:
        errs.append(f"{where}: no task lines found")
    errs.extend(artifacts.verify_tag_errors(chain))
    errs.extend(artifacts.gate_exemption_errors(chain))
    return errs


def _review(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    return [artifacts.closing_blocker(rid, level) for rid, level in artifacts.open_blocking_items(chain)]


def _close(chain: artifacts.Chain, root: Path) -> list[str]:
    return validate.validate(chain.slug_dir, root)


PREDICATES: dict[tuple[str, str], Predicate] = {
    ("full", "draft"): _full_draft,
    ("full", "plan"): _full_plan,
    ("full", "execute"): _full_execute,
    ("full", "review"): _review,
    ("full", "close"): _close,
    ("standard", "draft"): _standard_draft,
    ("standard", "execute"): _standard_execute,
    ("standard", "review"): _review,
    ("standard", "close"): _close,
}


def suggestions(chain: artifacts.Chain) -> list[str]:
    out: list[str] = []
    if chain.profile == "full":
        spec_exists = (chain.slug_dir / "spec.md").is_file()
        plan_exists = (chain.slug_dir / "plan.md").is_file()
        tasks_exists = (chain.slug_dir / "tasks.md").is_file()
        if spec_exists and not plan_exists:
            out.append("write plan.md")
        if plan_exists and not tasks_exists:
            out.append("write tasks.md")
        if tasks_exists and not chain.tasks:
            out.append("write task lines")
        if plan_exists and not artifacts.has_approach(chain):
            out.append("write plan approach")
    for line in chain.assumptions:
        parsed = grammar.parse_assumption(line)
        if parsed is not None and parsed[0] == "unconfirmed" and parsed[1]:
            out.append("confirm unconfirmed safety assumption")
            break
    return out


def project(slug_dir: Path, root: Path, config: FlowConfig | None = None) -> Projection | None:
    cfg = config if config is not None else load_flow()
    profile_name = infer_profile(cfg, slug_dir)
    if profile_name is None:
        return None
    chain = artifacts.load_chain(slug_dir)
    if chain is None:
        return None
    profile = cfg.profiles[profile_name]
    if not profile.nodes:
        raise FlowConfigError(f"flow.toml profiles.{profile_name}.nodes must be a non-empty string array")
    current = profile.nodes[-1]
    blockers: list[str] = []
    next_task = "none"
    summary: str | None = None
    for node in profile.nodes:
        node_blockers = PREDICATES[(profile_name, node)](chain, root)
        if node_blockers:
            current = node
            blockers = node_blockers
            next_task = "none"
            if node == "close":
                summary = artifacts.validation_failed_text(len(node_blockers))
            break
        current = node
        if node == "execute":
            unchecked = [t for t in chain.tasks if not t.checked]
            if unchecked:
                next_task = unchecked[0].tid
                break
    else:
        current = profile.nodes[-1]
    exit_code = 1 if blockers else 0
    prompt_path = cfg.prompts.get(current, "")
    prompt = f"references/{prompt_path}" if prompt_path else None
    return Projection(
        profile=profile_name,
        node=current,
        next_task=next_task,
        blockers=blockers,
        suggestions=suggestions(chain),
        exit_code=exit_code,
        summary=summary,
        prompt=prompt,
    )


def render_flow(proj: Projection) -> str:
    lines = [f"profile: {proj.profile}", f"node: {proj.node}", f"next: {proj.next_task}"]
    lines.append(f"prompt: {proj.prompt or 'none'}")
    if proj.blockers:
        lines.append("blockers:")
        for blocker in proj.blockers:
            lines.append(f"- {blocker}")
        if proj.summary is not None:
            lines.append(proj.summary)
    else:
        lines.append("blockers: none")
    lines.append("suggest: " + ("; ".join(proj.suggestions) if proj.suggestions else "none"))
    return "\n".join(lines)


def next_projection(slug_dir: Path, root: Path, config: FlowConfig | None = None) -> tuple[list[str], int]:
    cfg = config if config is not None else load_flow()
    chain = artifacts.load_chain(slug_dir)
    proj = project(slug_dir, root, cfg)
    open_blocking = len(artifacts.open_blocking_items(chain)) if chain is not None else 0
    if chain is None or proj is None:
        return ["task: none", "verify: none", f"open_blocking: {open_blocking}"], 1
    unchecked = [t for t in chain.tasks if not t.checked]
    if proj.blockers or not unchecked:
        return ["task: none", "verify: none", f"open_blocking: {open_blocking}"], 1
    task = unchecked[0]
    task_line = f"task: {task.tid} ({', '.join(task.ac_refs)})"
    cmd = grammar.verify_command(list(task.verify), "test")
    verify_line = "verify: " + (cmd if cmd is not None and cmd.strip() else "none")
    return [task_line, verify_line, f"open_blocking: {open_blocking}"], 0
