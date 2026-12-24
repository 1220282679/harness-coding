#!/usr/bin/env python3
"""derive-report.py -- print the on-demand traceable view (stdout only)."""

from __future__ import annotations

from pathlib import Path
import sys


def main(argv: list[str]) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from hc import report

    return report.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
