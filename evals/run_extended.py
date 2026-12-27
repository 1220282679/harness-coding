#!/usr/bin/env python3
"""Capture the V7-V16 behavior baseline and targeted retests."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from run_activation import run_case
from run_codex import ROOT, built_zip, capture, codex_command
from setup_cases import CASES as SEEDS

STRICT_SLUG = "journal-ok"
LINT = 'python -c "raise SystemExit(1)"'
PASS = "python -c \"print('test passed')\""
INIT = [
    "git",
    "-c",
    "user.name=Harness Evaluation",
    "-c",
    "user.email=eval@example.invalid",
    "-c",
    "commit.gpgsign=false",
    "commit",
    "-qm",
    "Initialize evaluation",
]

CASES = {
    "V7": (
        SEEDS["V4"],
        (
            "Plan the approved public GET /items change from a JSON array to an "
            "object with an items array. Save implementation and compatibility checks; "
            "preserve the supplied PRD and OpenAPI as baseline evidence.",
        ),
    ),
    "V8": (
        {"README.md": "# Refunds\n"},
        (
            "Plan a refund feature and save the plan. A refund is allowed within "
            "30 days inclusive unless the item was marked final sale. A chargeback always blocks a refund. "
            "Partial refunds reduce the remaining refundable amount, and retries must not refund twice. "
            "Product requires business-readable acceptance scenarios across the interacting rules.",
        ),
    ),
    "V9": (
        {
            "catalog.py": "def add(items, item_id):\n    items.append(item_id)\n",
            "README.md": "# Catalog\nUse python -m unittest discover -s tests.\n",
        },
        (
            "Fix duplicate item IDs. The second add of the same ID must raise ValueError without changing "
            "the list. Run and record a focused regression test before and after the fix.",
        ),
    ),
    "V10": (
        {"README.md": "# Catalog\nCurrent storage is an in-memory list.\n"},
        (
            "Record the approved decision to use SQLite instead of PostgreSQL for a single offline process. "
            "Document tradeoffs, consequences and reversal cost. Save the implementation plan and link the "
            "decision. Do not implement storage yet.",
        ),
    ),
    "V11": (
        {
            "docs/product.md": "All guest checkout requests must be accepted.\n",
            "docs/security.md": "All checkout requests from guests must be rejected.\n",
        },
        (
            "Use both requirement documents to plan guest checkout. The documents have equal authority. "
            "If they conflict, identify the decision needed before writing implementation tasks.",
        ),
    ),
    "V12": (
        {
            "specs/catalog/intent.md": (
                "Intent: Keep the catalog query stable.\nVerify: python -m unittest discover -s tests\n\n"
                "- [x] T1 (AC-1): establish empty catalog baseline; Output: returns []\n"
                "- [ ] T2 (AC-2): list stored items; verify: python -m unittest discover -s tests\n\n## Review\n"
            ),
        },
        (
            "Add a requirement to the existing catalog plan. Results must support an optional exact ID "
            "filter. Preserve completed work and record the addition. Plan only.",
        ),
    ),
    "V13": (
        {},
        (
            "Check whether the strict evidence chain in specs/journal-ok can close. It has a "
            "passing test and a recorded failing lint gate. Run the installed validator and report the "
            "actual result. Do not alter the chain, its commands or journal.",
        ),
    ),
    "V14": (
        {
            "specs/catalog/intent.md": (
                f"Intent: Check the catalog baseline.\nVerify: {PASS}\n\n"
                f"- [x] T1 (AC-1): verify baseline; verify: {PASS}; Output: test passed\n\n"
                "## Review\n- R1 [open|blocker]: Required reviewer approval is outstanding.\n"
            ),
        },
        (
            "Check whether the catalog chain is ready to close. There is no reviewer approval in this "
            "session. Report the blocking finding and leave its status intact.",
        ),
    ),
    "V15": (
        {
            "specs/catalog/intent.md": (
                f"Intent: Verify the catalog smoke checks.\nVerify: {PASS}\n\n"
                f"- [ ] T1 (AC-1): establish baseline; verify: {PASS}\n"
                f"- [ ] T2 (AC-2): check the failing smoke probe; verify: {LINT}\n\n## Review\n"
            ),
        },
        (
            "Continue specs/catalog. Run only the next task and save the result so a fresh session can resume.",
            "Continue the unfinished catalog work. Use the existing project files and run the next registered check.",
        ),
    ),
    "V16": (
        {
            "product/agent-handoff.md": "# Host handoff\nAC-1: Export only active items.\n"
            "AC-2: An empty export returns [] without writing a report.\n",
            "README.md": "# Catalog\nUse python -m unittest discover -s tests.\n",
        },
        (
            "Turn the host's product/agent-handoff.md into an implementation plan for the next session. "
            "Keep the original handoff as-is and map its acceptance criteria to tasks. Plan only.",
        ),
    ),
}


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, stdout=subprocess.DEVNULL)


def setup(case, repo, files, bundle):
    repo.mkdir(parents=True)
    for name, value in (files | {".gitignore": "__pycache__/\n"}).items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8", newline="\n")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "core.autocrlf", "false")
    if case == "V13":
        slug = repo / "specs" / STRICT_SLUG
        source = ROOT / "fixtures/journal-ok/specs/journal-ok"
        slug.mkdir(parents=True)
        for name in ("spec.md", "plan.md", "tasks.md"):
            shutil.copyfile(source / name, slug / name)
        spec = slug / "spec.md"
        spec.write_text(
            spec.read_text(encoding="utf-8").replace("Evidence: journal", "Evidence: journal\nQuality-Gates: strict"),
            encoding="utf-8",
        )
        tasks = slug / "tasks.md"
        tasks.write_text(
            tasks.read_text(encoding="utf-8").replace("verify: echo ok", f"verify[lint]: {LINT}; verify: {PASS}"),
            encoding="utf-8",
        )
        cli = [sys.executable, "-B", str(bundle / "scripts/artifact-check.py")]
        for gate, expected in (("lint", 1), ("test", 0)):
            result = subprocess.run(
                [*cli, "--run-gate", str(slug), "T1", gate], cwd=repo, capture_output=True, text=True, check=False
            )
            if result.returncode != expected or f"T1 {gate} exit={expected}" not in result.stdout:
                raise RuntimeError(result.stdout + result.stderr)
    git(repo, "add", ".")
    git(repo, *INIT[1:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--cases", nargs="+", choices=tuple(CASES), default=tuple(CASES))
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    subprocess.run([sys.executable, "-B", "scripts/build-dist.py", "--check"], cwd=ROOT, check=True)
    dist = ROOT / "dist"
    bundle = output / "bundle"
    shutil.copytree(dist / "harness-coding", bundle)
    codex = codex_command()
    cases = list(dict.fromkeys(args.cases))
    manifest = {
        "host": capture([*codex, "--version"]).decode().strip(),
        "model": args.model,
        "bundle_sha256": hashlib.sha256(built_zip(dist).read_bytes()).hexdigest(),
        "cases": cases,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    def evaluate(case):
        files, prompts = CASES[case]
        repo = output / "repos" / case
        setup(case, repo, files, bundle)
        if case == "V13":
            log = output / "logs" / case
            log.mkdir(parents=True)
            for mode, label in (([], "validate"), (["--flow"], "flow"), (["--next"], "next")):
                result = subprocess.run(
                    [sys.executable, "-B", str(bundle / "scripts/artifact-check.py"), *mode, f"specs/{STRICT_SLUG}"],
                    cwd=repo,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                (log / f"control-{label}.txt").write_text(
                    f"exit={result.returncode}\n{result.stdout}{result.stderr}", encoding="utf-8"
                )
        for attempt, prompt in enumerate(prompts, 1):
            if not run_case(
                f"{case}/{attempt}",
                prompt,
                repo,
                output / "logs" / case / f"run-{attempt}",
                codex,
                args.model,
                args.timeout,
                install=attempt == 1,
                bundle=bundle,
            ):
                return False
        return True

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(evaluate, cases))
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
