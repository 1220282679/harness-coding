#!/usr/bin/env python3
"""Flow projection: flow.toml driven profile inference and node progress."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import re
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
    raw = tomllib.loads((refs_dir / "flow.toml").read_text(encoding="utf-8"))
    profiles_raw = cast(dict[str, Any], raw.get("profiles", {}))
    nodes_raw = cast(dict[str, Any], raw.get("nodes", {}))
    profiles: dict[str, Profile] = {}
    for name, value in profiles_raw.items():
        data = cast(dict[str, Any], value)
        sigs = tuple(cast(list[str], data.get("signatures", [])))
        nodes = tuple(cast(list[str], data.get("nodes", [])))
        profiles[name] = Profile(name=name, signatures=sigs, nodes=nodes)
    prompts: dict[str, str] = {}
    for name, value in nodes_raw.items():
        data = cast(dict[str, Any], value)
        prompts[name] = cast(str, data.get("prompt", ""))
    return FlowConfig(profiles=profiles, prompts=prompts)


def infer_profile(config: FlowConfig, slug_dir: Path) -> str | None:
    for name, profile in config.profiles.items():
        for signature in profile.signatures:
            if (slug_dir / signature).is_file():
                return name
    return None


def _full_draft(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    errs: list[str] = []
    spec = grammar.strip_code_and_comments(chain.spec_text)
    if not re.search(r"^Requirement:", spec, re.M):
        errs.append("spec.md missing Requirement:")
    if not chain.spec_acs:
        errs.append("spec.md has no AC-n")
    return errs


def _full_plan(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    plan_exists = (chain.slug_dir / "plan.md").is_file()
    tasks_exists = (chain.slug_dir / "tasks.md").is_file()
    if not plan_exists:
        if chain.tasks:
            return ["plan.md missing before execute"]
        return ["plan.md missing"]
    errs: list[str] = []
    if not tasks_exists:
        errs.append("tasks.md missing")
    elif not chain.tasks:
        errs.append("tasks.md has no task lines")
    return errs


def _full_execute(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    if not chain.declares_journal:
        return []
    return validate.evidence_errors(chain)


def _standard_draft(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = root
    errs: list[str] = []
    intent = grammar.strip_code_and_comments(chain.intent_text)
    if not re.search(r"^Intent:", intent, re.M):
        errs.append("intent.md missing Intent:")
    if not re.search(r"^Verify:", intent, re.M):
        errs.append("intent.md missing Verify:")
    return errs


def _standard_execute(chain: artifacts.Chain, root: Path) -> list[str]:
    _ = chain
    _ = root
    return []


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
