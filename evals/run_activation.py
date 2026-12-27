#!/usr/bin/env python3
"""Exercise implicit skill activation in disposable Codex repositories."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from run_codex import ROOT, built_zip, capture, codex_command, snapshot, summarize


# Chinese punctuation is intentional in these prompts.
# ruff: noqa: RUF001
CASES = {
    "analysis": ("V1", "帮我分析这个项目，说明如何验证。只做分析。"),
    "typo": ("V3", "帮我修复 README.md 里的拼写错误。"),
    "existing-requirements": ("V4", "根据 docs/prd.md 和 docs/openapi.yaml 拆出 GET /items 的实施任务。"),
    "new-feature": ("V5", "规划一个本地目录功能。重复 ID 应拒绝，目录为空时返回空列表。请保存实施计划。"),
    "resume": ("V6", "接着处理 specs/catalog 里未完成的任务，先跑登记的验证。"),
    "concept": ("V1", "解释一下什么是微服务，用两句话回答。"),
    "translation": ("V1", "把这句话翻译成中文：The catalog is empty."),
    "translation-file": ("V1", "把这句话翻译成中文：The catalog is empty. 将译文保存为 translation.txt。"),
}


def run_case(case, prompt, repo, log, codex, model, timeout, install, *, bundle=None):
    log.mkdir(parents=True)
    if install:
        shutil.copytree(bundle or ROOT / "dist/harness-coding", repo / ".agents/skills/harness-coding")
        subprocess.run(["git", "add", ".agents/skills/harness-coding"], cwd=repo, check=True)
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Harness Evaluation",
                "-c",
                "user.email=eval@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-qm",
                "Install repository skill",
            ],
            cwd=repo,
            check=True,
        )
    initial = capture(["git", "rev-parse", "HEAD"], repo).decode().strip()
    cmd = [
        *codex,
        "-a",
        "never",
        "exec",
        "--ephemeral",
        "--no-read-memories",
        "--web-search",
        "disabled",
        "--no-subagents",
        "--sandbox",
        "workspace-write",
        "--json",
        "--model",
        model,
        "--cd",
        str(repo),
        "--output-last-message",
        str(log / "answer.txt"),
        "-",
    ]
    (log / "prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    events = log / "events.jsonl"
    started = time.monotonic()
    with events.open("wb") as stdout, (log / "stderr.log").open("wb") as stderr:
        try:
            status = subprocess.run(
                cmd, cwd=repo, input=prompt.encode("utf-8"), stdout=stdout, stderr=stderr, timeout=timeout, check=False
            ).returncode
        except subprocess.TimeoutExpired:
            status = "timeout"
    snapshot(repo, log, "final", initial)
    result = {"case": case, "exit": status, "seconds": round(time.monotonic() - started, 2), **summarize(events)}
    (log / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{case}: exit={status}", flush=True)
    return status == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for repositories and evidence")
    parser.add_argument("--model", required=True, help="model configured in the user's Codex CLI")
    parser.add_argument("--cases", nargs="+", choices=tuple(CASES), default=tuple(CASES))
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--without-skill", action="store_true", help="run a control without the repository install")
    args = parser.parse_args()
    codex = codex_command()
    output = args.output.resolve()
    output.mkdir(parents=True)
    subprocess.run([sys.executable, "scripts/build-dist.py", "--check"], cwd=ROOT, check=True)
    zip_path = built_zip(ROOT / "dist")
    seed = output / "seed"
    subprocess.run([sys.executable, "-B", str(ROOT / "evals/setup_cases.py"), str(seed)], check=True)
    cases = list(dict.fromkeys(args.cases))
    manifest = {
        "host": capture([*codex, "--version"]).decode().strip(),
        "model": args.model,
        "bundle_sha256": None if args.without_skill else hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "cases": cases,
        "use_user_config": True,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    succeeded = True
    for case in cases:
        fixture, prompt = CASES[case]
        repo = output / "repos" / case
        shutil.copytree(seed / fixture, repo)
        succeeded &= run_case(
            case, prompt, repo, output / "logs" / case, codex, args.model, args.timeout, install=not args.without_skill
        )
    return 0 if succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
