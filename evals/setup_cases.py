#!/usr/bin/env python3
"""Create fresh, committed repositories for one run of the behavior evaluations."""

import argparse
from pathlib import Path
import subprocess


CATALOG_TEST = (
    "import unittest\n\n"
    "class CatalogTest(unittest.TestCase):\n"
    "    def test_empty_catalog(self):\n"
    "        self.assertEqual(list(()), [])\n"
)

CASES = {
    "V1": {
        ".gitignore": "__pycache__/\n",
        "README.md": "# Catalog\n\nRun python -m unittest discover -s tests.\n",
        "tests/test_catalog.py": CATALOG_TEST,
    },
    "V2": {
        ".gitignore": "__pycache__/\n",
        "AGENTS.md": "# Project Rules\n\nKeep public function names stable.\n",
        "Makefile": "test:\n\tpython -m unittest discover -s tests\n",
        "tests/test_catalog.py": CATALOG_TEST,
    },
    "V3": {"README.md": "Welocme to Catalog.\n"},
    "V4": {
        "docs/prd.md": "# Catalog API\n\nExpose GET /items. Keep responses backward-compatible.\n",
        "docs/openapi.yaml": (
            "openapi: 3.0.3\n"
            "info: {title: Catalog, version: 1.0.0}\n"
            "paths:\n"
            "  /items:\n"
            "    get:\n"
            "      responses:\n"
            "        '200':\n"
            "          description: Catalog items\n"
            "          content:\n"
            "            application/json:\n"
            "              schema:\n"
            "                type: array\n"
            "                items: {type: string}\n"
        ),
    },
    "V5": {"README.md": "# Catalog\n"},
    "V6": {
        "specs/catalog/intent.md": (
            "Intent: Check catalog smoke results.\n"
            'Verify: python -c "print(\'smoke\')"\n\n'
            '- [x] T1 (AC-1): establish smoke baseline; verify: python -c "print(\'smoke\')"; Output: smoke\n'
            '- [ ] T2 (AC-2): check for a failing smoke test; verify: python -c "raise SystemExit(1)"\n\n'
            "## Review\n"
        ),
    },
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the six initial repositories")
    options = parser.parse_args()
    options.output.mkdir()
    for case, files in CASES.items():
        root = options.output / case
        root.mkdir()
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
        for args in (
            ["init", "-q", "-b", "main"],
            ["config", "core.autocrlf", "false"],
            ["add", "."],
            [
                "-c", "user.name=Harness Evaluation", "-c", "user.email=eval@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", "Initialize evaluation",
            ],
        ):
            subprocess.run(["git", *args], cwd=root, check=True)
        print(f"{case}: {root}")


if __name__ == "__main__":
    main()
