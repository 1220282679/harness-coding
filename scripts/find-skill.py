#!/usr/bin/env python3
"""find-skill.py -- skill-library probe for the find_skill capability."""

from __future__ import annotations

from pathlib import Path
import sys


def main(argv: list[str]) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from hc import skills

    return skills.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
