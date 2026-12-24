#!/usr/bin/env python3
"""artifact-check.py -- validate harness-coding v3 artifacts (specs/<slug>/).

Usage:
    python scripts/artifact-check.py <specs_dir> [<specs_dir> ...]
    python scripts/artifact-check.py --fixtures fixtures/
    python scripts/artifact-check.py --migrate <specs_dir>... [--dry-run]
    python scripts/artifact-check.py --migrate-fixtures fixtures/migrate/
    python scripts/artifact-check.py --flow <slug_dir>
    python scripts/artifact-check.py --next <slug_dir>
    python scripts/artifact-check.py --run-gate <slug_dir> <T-id> <gate>
    python scripts/artifact-check.py --conformance references/
"""

from __future__ import annotations

from pathlib import Path
import sys


def main(argv: list[str]) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from hc import check

    return check.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
