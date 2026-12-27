#!/usr/bin/env python3
"""Publish the rolling main bundle after all build gates have passed."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess

TAG = "latest"
PREFIX = "harness-coding-main-"


def command(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, check=check, capture_output=True, text=True, encoding="utf-8")


def publish(commit: str, bundle: Path) -> None:
    remote = command("git", "ls-remote", "--exit-code", "origin", "refs/heads/main")
    if remote.stdout.split()[0] != commit:
        print(f"Skipping rolling release for superseded commit {commit}")
        return

    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    notes = f"Rolling build from main.\n\n- commit: {commit}\n- zip: {bundle.name}\n- zip sha256: {digest}"
    release = command("gh", "release", "view", TAG, "--json", "assets", check=False)
    if release.returncode:
        command(
            "gh",
            "release",
            "create",
            TAG,
            str(bundle),
            "--prerelease",
            "--target",
            commit,
            "--title",
            "Rolling build (latest)",
            "--notes",
            notes,
        )
        return

    assets = {asset["name"] for asset in json.loads(release.stdout)["assets"]}
    if bundle.name not in assets:
        command("gh", "release", "upload", TAG, str(bundle))
    current = command("gh", "release", "view", TAG, "--json", "assets")
    if bundle.name not in {asset["name"] for asset in json.loads(current.stdout)["assets"]}:
        raise RuntimeError(f"Rolling asset is missing after upload: {bundle.name}")
    command("gh", "release", "edit", TAG, "--notes", notes)
    for old in sorted(assets):
        if old.startswith(PREFIX) and old != bundle.name:
            command("gh", "release", "delete-asset", TAG, old, "--yes")


if __name__ == "__main__":
    sha = os.environ["GITHUB_SHA"]
    try:
        publish(sha, Path("dist") / f"{PREFIX}{sha[:7]}.zip")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.stderr.strip() or str(exc)) from exc
