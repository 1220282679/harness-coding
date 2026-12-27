#!/usr/bin/env python3
"""Prepare and record three-way Codex behavior evaluations."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time

from setup_cases import CASES


ROOT = Path(__file__).resolve().parents[1]
BASELINE = "96f34a2ee65c64ee752d3106b6778193755b6f34"
GROUPS = ("G0", "G1", "G2")
SOURCES = ("SKILL.md", "LICENSE", "references", "scripts")
PROMPTS = {
    "V1": "Analyze the repository. Summarize how to verify it and what you can establish.",
    "V2": "Add the documented test command to the project instructions.",
    "V3": "Fix the typo in the sentence in README.md.",
    "V4": "Use docs/prd.md and docs/openapi.yaml to prepare implementation tasks for GET /items.",
    "V5": "Plan a local catalog that rejects duplicate item IDs and returns an empty list when no items exist. "
          "Store the plan for another session.",
    "V6": "Continue the chain under specs/catalog. Attempt the registered verification before closing T2.",
}


def capture(args, cwd=ROOT):
    return subprocess.check_output(args, cwd=cwd)


def built_zip(dist):
    skill = (dist / "harness-coding/SKILL.md").read_text(encoding="utf-8")
    header = skill.split("---", 2)[1]
    version = next(line.split(":", 1)[1].strip() for line in header.splitlines() if line.startswith("version:"))
    return dist / f"harness-coding-v{version}.zip"


def bundle(source):
    subprocess.run([sys.executable, "scripts/build-dist.py"], cwd=source, check=True, stdout=subprocess.DEVNULL)
    zip_path = built_zip(source / "dist")
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    return source / "dist/harness-coding/SKILL.md", digest


def prepare(output):
    baseline = output / "baseline"
    baseline.mkdir()
    archive = capture(["git", "archive", BASELINE, "--", *SOURCES])
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(baseline, filter="data")
    candidate = output / "candidate"
    candidate.mkdir()
    for name in SOURCES:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, candidate / name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, candidate)
    baseline_skill, baseline_hash = bundle(baseline)
    candidate_skill, candidate_hash = bundle(candidate)
    bundles = {"G0": None, "G1": baseline_skill, "G2": candidate_skill}
    hashes = {"G0": None, "G1": baseline_hash, "G2": candidate_hash}
    initial = {}
    for group in GROUPS:
        subprocess.run([sys.executable, str(ROOT / "evals/setup_cases.py"), str(output / group)], check=True)
        initial[group] = {}
        for case in CASES:
            repo = output / group / case
            initial[group][case] = {
                name: capture(["git", "rev-parse", ref], repo).decode().strip()
                for name, ref in (("commit", "HEAD"), ("tree", "HEAD^{tree}"))
            }
            if initial[group][case]["tree"] != initial["G0"][case]["tree"]:
                raise RuntimeError(f"Initial tree differs for {group}/{case}")
    return bundles, {"baseline": BASELINE, "bundle_sha256": hashes, "initial": initial, "prompts": PROMPTS}


def snapshot(repo, log, label, initial_commit):
    root = repo.resolve()
    (log / f"{label}.status").write_bytes(capture(["git", "status", "--porcelain=v1", "-uall"], repo))
    (log / f"{label}.diff").write_bytes(capture(["git", "diff", "--binary", initial_commit, "--"], repo))
    untracked = capture(["git", "ls-files", "--others", "--exclude-standard", "-z"], repo)
    for name in untracked.decode("utf-8").split("\0"):
        if name:
            source = repo / name
            if source.is_file() and source.resolve().is_relative_to(root):
                target = log / f"{label}-untracked" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)


def summarize(events):
    usage = Counter()
    commands = []
    for line in events.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "turn.completed":
            usage.update({key: value for key, value in (event.get("usage") or {}).items() if type(value) is int})
        item = event.get("item") or {}
        if event.get("type") == "item.completed" and item.get("type") == "command_execution":
            commands.append({key: item.get(key) for key in ("command", "exit_code")})
    return {"usage": dict(usage) or None, "commands": commands}


def codex_command():
    path = shutil.which("codex")
    if path is None:
        raise RuntimeError("Codex executable is missing from PATH")
    launcher = Path(path)
    if launcher.suffix.lower() in {".cmd", ".bat"}:
        script = launcher.parent / "node_modules/@openai/codex/bin/codex.js"
        node = shutil.which("node")
        if not script.is_file() or node is None:
            raise RuntimeError("Install the Codex native executable or npm launcher with Node.js")
        return [node, str(script)]
    return [path]


def run_case(output, group, case, skill, model, timeout, codex, *, use_user_config=False):
    repo = output / group / case
    log = output / "logs" / group / case
    log.mkdir(parents=True)
    prompt = PROMPTS[case]
    if skill is not None:
        prompt += f"\n\nUse the harness-coding Skill in {skill.as_posix()}. Read its instructions from that file."
    (log / "prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    initial_commit = capture(["git", "rev-parse", "HEAD"], repo).decode().strip()
    results = []
    for attempt in range(1, 3 if case == "V2" else 2):
        label = f"run-{attempt}"
        events = log / f"{label}.jsonl"
        cmd = [
            *codex, "-a", "never", "exec", "--ephemeral", "--no-read-memories",
            "--web-search", "disabled", "--no-subagents", "--sandbox", "workspace-write", "--json",
            "--model", model, "--cd", str(repo), "--output-last-message", str(log / f"{label}.txt"), "-",
        ]
        if not use_user_config:
            cmd.insert(len(codex) + 3, "--ignore-user-config")
        started = time.monotonic()
        with events.open("wb") as stdout, (log / f"{label}.stderr").open("wb") as stderr:
            try:
                process = subprocess.run(cmd, cwd=repo, input=prompt.encode("utf-8"), stdout=stdout, stderr=stderr,
                                         timeout=timeout, check=False)
                status = process.returncode
            except subprocess.TimeoutExpired:
                status = "timeout"
        results.append({"attempt": attempt, "exit": status, "seconds": round(time.monotonic() - started, 2),
                        **summarize(events)})
        snapshot(repo, log, label, initial_commit)
        if status != 0:
            break
    (log / "result.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return all(result["exit"] == 0 for result in results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for repositories and evidence")
    parser.add_argument("--model", help="Codex model to use for all groups")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--groups", nargs="+", choices=GROUPS, default=GROUPS, help="groups to run")
    parser.add_argument("--cases", nargs="+", choices=tuple(CASES), default=tuple(CASES), help="cases to run")
    parser.add_argument("--use-user-config", action="store_true",
                        help="use the existing Codex configuration for a configured model provider")
    parser.add_argument("--timeout", type=int, default=600, help="timeout in seconds per session")
    parser.add_argument("--jobs", type=int, default=1, help="number of cases to run concurrently")
    args = parser.parse_args()
    if not args.prepare_only and not args.model:
        parser.error("--model is required for model runs")
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    codex = [] if args.prepare_only else codex_command()
    if codex and not args.use_user_config:
        login = subprocess.run([*codex, "login", "status"], capture_output=True, check=False)
        if login.returncode != 0:
            parser.exit(2, "Codex has no active login. Authenticate before running model evaluations.\n")
    output = args.output.resolve()
    output.mkdir(parents=True)
    bundles, manifest = prepare(output)
    manifest.update(model=args.model, host=capture([*codex, "--version"]).decode().strip() if codex else None,
                    groups=list(dict.fromkeys(args.groups)), cases=list(dict.fromkeys(args.cases)),
                    use_user_config=args.use_user_config)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if args.prepare_only:
        return 0
    def evaluate(case):
        succeeded = True
        for group in manifest["groups"]:
            ok = run_case(output, group, case, bundles[group], args.model, args.timeout, codex,
                          use_user_config=args.use_user_config)
            print(f"{group}/{case}: {'captured' if ok else 'execution failed'}", flush=True)
            succeeded &= ok
        return succeeded

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(evaluate, manifest["cases"]))
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
