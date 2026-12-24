#!/usr/bin/env python3
"""build-dist.py -- release packaging: build the slim, installable skill bundle.

Usage:
    python scripts/build-dist.py [--out dist] [--no-zip] [--zip-stem NAME]

Builds the runtime surface a harness loads into <out>/harness-coding/:

    SKILL.md + references/** + scripts/*.py + scripts/hc/**/*.py + LICENSE

and (by default) a release zip <out>/harness-coding-v<version>.zip, the
version read from SKILL.md frontmatter. --zip-stem overrides the zip's
file name (stem + ".zip") without touching SKILL.md -- used by the
rolling release lane (CI main-push builds name the zip after the
commit SHA; versioned tag pushes keep the default). The bundle is
defined by an ALLOWLIST, not a blocklist: dev-only files (README,
CHANGELOG, design docs, fixtures/, specs/, .claude/, opencode.json,
.git*) can never leak into a bundle even when new ones appear in the
repo. build-dist.py excludes itself -- the packager is not runtime
surface.

Cross-platform reproducibility -- guaranteed by construction, not by
expectation: zip entries are STORED (no compression) with pinned
metadata (create_system = 3, external_attr = 0o644, fixed timestamps,
forward-slash names). DEFLATED was dropped on empirical grounds: the
v2.3.7 comparison this build had been waiting for since v2.3.6 came
back negative -- the CI (ubuntu) build and a same-content Windows build
had the SAME compressed size (45.4 KB) but different sha256
(bfa9986c... vs e6f1a290...). zlib's deflate output varies across
platforms/zlib builds at any compression level, so no deflate setting
can pin the bytes. A stored entry is a raw copy plus CRC32 -- both
deterministic -- so identical content MUST yield an identical zip on
any machine or Python build. Cost: the zip grows to the uncompressed
bundle size (~100 KB), trivial for an installable skill.

Copied text files are additionally normalized CRLF -> LF, defensively:
.gitattributes (eol=lf) only governs fresh checkouts, so a stale
working tree could in principle drift (byte-level audit 2026-11-17:
every current tree, blob and zip is already LF-only; the normalization
is a no-op today). All allowlisted files are text (md/py/LICENSE); no
binary enters the bundle.

Safety: only <out>/harness-coding/ is ever cleaned, and --out must
resolve inside the repo (and not be the repo root), so a misdirected
--out cannot destroy source. The build verifies itself: every copied
file is compared against its normalized source and the bundle tree is
checked for missing/extra files (and for any CRLF that survived) before
the zip is written. Zip entries use forward slashes and a fixed
timestamp -- builds of the same content are reproducible byte-for-byte.

Pure standard library; zero third-party dependencies.
Exit codes: 0 = built and verified, 1 = any failure.
"""

import argparse
import re
import shutil
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
VERSION_RE = re.compile(r"^version:\s*(\S+)", re.M)
TOP_FILES = ("SKILL.md", "LICENSE")
COPY_DIRS = ("references", "scripts")
RUNTIME_SCRIPTS = ("artifact-check.py", "derive-report.py", "find-skill.py")
SELF = "build-dist.py"  # the packager does not ship in the bundle
BUNDLE_NAME = "harness-coding"
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)  # fixed timestamp -> reproducible zips

INSTALL_HINTS = (
    ("Claude Code", "<project>/.claude/skills/  or  ~/.claude/skills/"),
    ("opencode", "<project>/.opencode/skills/  or  ~/.config/opencode/skills/"),
    ("Codex", "<project>/.codex/skills/  or  ~/.codex/skills/"),
    ("WorkBuddy", "<project>/.workbuddy/skills/  or  ~/.workbuddy/skills/"),
)


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)


def read_version() -> str | None:
    text = (REPO / "SKILL.md").read_text(encoding="utf-8")
    m = VERSION_RE.search(text)
    if not m:
        fail("no 'version:' field in SKILL.md frontmatter")
        return None
    return m.group(1)


def collect_sources() -> list[tuple[Path, Path]] | None:
    """Allowlisted (relpath, src) pairs; None + message on a broken surface."""
    files = []
    for name in TOP_FILES:
        p = REPO / name
        if not p.is_file():
            fail(f"required file missing: {name}")
            return None
        files.append((Path(name), p))
    for dirname in COPY_DIRS:
        d = REPO / dirname
        if not d.is_dir():
            fail(f"required directory missing: {dirname}")
            return None
        for p in sorted(d.rglob("*")):
            if not p.is_file():
                continue
            if dirname == "scripts":
                if p.suffix != ".py" or "__pycache__" in p.parts:
                    continue
                if p.name == SELF:
                    continue
            files.append((p.relative_to(REPO), p))
    included = {rel.as_posix() for rel, _ in files}
    for required in RUNTIME_SCRIPTS:
        rel_path = f"scripts/{required}"
        if rel_path not in included:
            fail(f"runtime script missing from scripts/: {required}")
            return None
    hc_dir = REPO / "scripts" / "hc"
    if not hc_dir.is_dir():
        fail("required directory missing: scripts/hc")
        return None
    kernel = sorted(p for p in hc_dir.rglob("*.py") if "__pycache__" not in p.parts)
    for module in kernel:
        rel_path = module.relative_to(REPO).as_posix()
        if rel_path not in included:
            fail(f"kernel module missing from bundle sources: {rel_path}")
            return None
    return sorted(files)


def resolve_out_dir(out_arg: str) -> Path | None:
    """Anchor --out inside the repo; refuse the repo root itself."""
    out_dir = Path(out_arg)
    if not out_dir.is_absolute():
        out_dir = REPO / out_dir
    out_dir = out_dir.resolve()
    if out_dir == REPO or REPO not in out_dir.parents:
        fail(f"--out must be a directory inside the repo (got '{out_arg}')")
        return None
    return out_dir


def normalize_bytes(data: bytes) -> bytes:
    """CRLF -> LF: make the bundle independent of the working tree's
    line-ending state (see the docstring; found via the v2.3.4 release
    comparison). All allowlisted files are text, so this is safe."""
    return data.replace(b"\r\n", b"\n")


def build_bundle(out_dir: Path, sources: list[tuple[Path, Path]]) -> Path:
    """Copy the allowlist into <out>/harness-coding/ (only this subdir is
    cleaned), normalizing line endings on the way in."""
    bundle = out_dir / BUNDLE_NAME
    if bundle.exists():
        shutil.rmtree(bundle)  # blast radius: the bundle dir only
    bundle.mkdir(parents=True)
    for rel, src in sources:
        dst = bundle / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(normalize_bytes(src.read_bytes()))
    return bundle


def verify_bundle(bundle: Path, sources: list[tuple[Path, Path]]) -> list[str]:
    errs = []
    expected = {rel for rel, _ in sources}
    actual = {p.relative_to(bundle) for p in bundle.rglob("*") if p.is_file()}
    for rel in sorted(expected - actual):
        errs.append(f"missing from bundle: {rel}")
    for rel in sorted(actual - expected):
        errs.append(f"unexpected extra in bundle: {rel}")
    for rel, src in sources:
        f = bundle / rel
        if f.is_file():
            want = normalize_bytes(src.read_bytes())
            got = f.read_bytes()
            if got != want:
                errs.append(f"not identical to normalized source: {rel}")
            if b"\r\n" in got:
                errs.append(f"CRLF survived normalization: {rel}")
    return errs


def write_zip(out_dir: Path, bundle: Path, zip_stem: str) -> Path:
    zip_path = out_dir / f"{zip_stem}.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for p in sorted(bundle.rglob("*")):
            if not p.is_file():
                continue
            arc = p.relative_to(bundle.parent).as_posix()
            info = zipfile.ZipInfo(arc, date_time=ZIP_EPOCH)
            info.create_system = 3  # pin Unix (metadata identity)
            info.external_attr = 0o644 << 16
            # STORED, not DEFLATED: zlib deflate output varies across
            # platforms/zlib builds (empirical: v2.3.7 CI bfa9986c... vs
            # Windows e6f1a290..., same size, different bytes). A stored
            # entry is a raw copy + CRC32 -- deterministic by construction.
            info.compress_type = zipfile.ZIP_STORED
            zf.writestr(info, p.read_bytes())
    return zip_path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="build the slim, installable skill bundle under dist/")
    ap.add_argument("--out", default="dist", help="output directory inside the repo (default: dist)")
    ap.add_argument("--no-zip", action="store_true", help="skip the release zip")
    ap.add_argument(
        "--zip-stem",
        default=None,
        help="override the zip file name (stem, '.zip' appended); default: harness-coding-v<version> from SKILL.md",
    )
    args = ap.parse_args(argv)

    version = read_version()
    if version is None:
        return 1
    zip_stem = args.zip_stem or f"{BUNDLE_NAME}-v{version}"
    sources = collect_sources()
    if sources is None:
        return 1
    out_dir = resolve_out_dir(args.out)
    if out_dir is None:
        return 1

    bundle = build_bundle(out_dir, sources)
    errs = verify_bundle(bundle, sources)
    if errs:
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        fail("bundle verification failed")
        return 1

    total = sum(src.stat().st_size for _, src in sources)
    print(f"OK dist verified: {len(sources)} files, {total} bytes -> {bundle}")
    for rel, src in sources:
        print(f"  {rel.as_posix()}  ({src.stat().st_size} B)")

    if not args.no_zip:
        zip_path = write_zip(out_dir, bundle, zip_stem)
        print(f"OK release zip: {zip_path.name}")

    print("\ninstall: copy or link the bundle dir into a skills directory --")
    for harness, path in INSTALL_HINTS:
        print(f"  {harness}: {path}")
    print(
        "host project: allow 'python scripts/artifact-check.py*', "
        "'python scripts/derive-report.py*' and 'python scripts/find-skill.py*' "
        "(see README)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
