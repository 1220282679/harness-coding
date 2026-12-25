#!/usr/bin/env python3
"""build-dist.py -- release packaging: build the slim, installable skill bundle.

Usage:
    python scripts/build-dist.py [--out dist] [--no-zip] [--zip-stem NAME] [--check]

Builds the runtime surface a harness loads into <out>/harness-coding/:

    SKILL.md + LICENSE + references/** + scripts/<runtime entrypoints>
    + scripts/hc/**/*.py

and (by default) a release zip <out>/harness-coding-v<version>.zip, the
version read from SKILL.md frontmatter. --zip-stem overrides the zip's
file name (stem + ".zip") without touching SKILL.md -- used by the
rolling release lane (CI main-push builds name the zip after the
commit SHA; versioned tag pushes keep the default). The bundle is
defined by an ALLOWLIST, not a blocklist: only the three runtime
entrypoints (RUNTIME_SCRIPTS) and Python modules under scripts/hc/ are
copied from scripts/, so dev-only files (README, CHANGELOG, design
docs, fixtures/, specs/, docs/, requirements-dev.txt, .github/, .git*)
and any unrelated helper added under scripts/ can never leak into a
bundle. build-dist.py excludes itself by construction -- the packager
is not on the allowlist.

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

Safety: --out must resolve inside the repo, be a directory (or absent),
and sit outside the source directories references/ and scripts/ (and not
be the repo root), so a misdirected --out cannot destroy source or
pollute the allowlist. A non-directory or symlink at <out>/harness-coding
is refused instead of being removed. --zip-stem must be a plain file name
without path separators, so a zip always lands directly in --out.
The build is transactional: the allowlist is written into a hidden
staging directory under --out and verified (every copied file compared
against its normalized source, missing/extra files and surviving CRLF
checked) before the previous bundle is swapped aside. Any failure removes
staging/temp files and restores the previous bundle and zip, so a failed
build leaves no partial output behind. The release zip is written to a
hidden temp file and atomically replaces the final zip only after the
bundle commits. Zip entries use forward slashes and a fixed timestamp --
builds of the same content are reproducible byte-for-byte.

--check verifies that an existing bundle and release zip already match the
normalized sources (entry set and bytes) without writing anything, exiting 1
on drift so CI or a local verification pass can detect a stale dist/.

Pure standard library; zero third-party dependencies.
Exit codes: 0 = built and verified (or --check clean), 1 = any failure.
"""

import argparse
import contextlib
import io
import os
import re
import shutil
import sys
import time
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
VERSION_RE = re.compile(r"^version:\s*(\S+)", re.M)
TOP_FILES = ("SKILL.md", "LICENSE")
RUNTIME_SCRIPTS = ("artifact-check.py", "derive-report.py", "find-skill.py")
BUNDLE_NAME = "harness-coding"
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)  # fixed timestamp -> reproducible zips

INSTALL_HINTS = (
    ("Claude Code", "<project>/.claude/skills/  or  ~/.claude/skills/"),
    ("opencode", "<project>/.opencode/skills/  or  ~/.config/opencode/skills/"),
    ("Codex", "<project>/.codex/skills/  or  ~/.codex/skills/"),
    ("WorkBuddy", "<project>/.workbuddy/skills/  or  ~/.workbuddy/skills/"),
    ("Agent Skills", "<project>/.agents/skills/  or  ~/.agents/skills/"),
)


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)


def read_version() -> str | None:
    path = REPO / "SKILL.md"
    if not path.is_file():
        fail("required file missing: SKILL.md")
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        fail(f"cannot read SKILL.md: {exc}")
        return None
    m = VERSION_RE.search(text)
    if not m:
        fail("no 'version:' field in SKILL.md frontmatter")
        return None
    return m.group(1)


def collect_sources() -> list[tuple[Path, Path]] | None:
    """Allowlisted (relpath, src) pairs; None + message on a broken surface."""
    files: list[tuple[Path, Path]] = []
    for name in TOP_FILES:
        p = REPO / name
        if not p.is_file():
            fail(f"required file missing: {name}")
            return None
        files.append((Path(name), p))
    refs = REPO / "references"
    if not refs.is_dir():
        fail("required directory missing: references")
        return None
    for p in sorted(refs.rglob("*")):
        if p.is_file():
            files.append((p.relative_to(REPO), p))
    scripts = REPO / "scripts"
    if not scripts.is_dir():
        fail("required directory missing: scripts")
        return None
    for name in RUNTIME_SCRIPTS:
        p = scripts / name
        if not p.is_file():
            fail(f"runtime script missing from scripts/: {name}")
            return None
        files.append((p.relative_to(REPO), p))
    hc_dir = scripts / "hc"
    if not hc_dir.is_dir():
        fail("required directory missing: scripts/hc")
        return None
    kernel = sorted(p for p in hc_dir.rglob("*.py") if "__pycache__" not in p.parts)
    if not kernel:
        fail("no kernel modules found under scripts/hc")
        return None
    for module in kernel:
        files.append((module.relative_to(REPO), module))
    return sorted(files)


def resolve_out_dir(out_arg: str) -> Path | None:
    """Anchor --out inside the repo; refuse source dirs and non-directories."""
    out_dir = Path(out_arg)
    if not out_dir.is_absolute():
        out_dir = REPO / out_dir
    out_dir = out_dir.resolve()
    if out_dir == REPO or REPO not in out_dir.parents:
        fail(f"--out must be a directory inside the repo (got '{out_arg}')")
        return None
    for source_dir in ("references", "scripts"):
        if out_dir.is_relative_to((REPO / source_dir).resolve()):
            fail(f"--out must not be inside {source_dir}/ (got '{out_arg}')")
            return None
    if out_dir.exists() and not out_dir.is_dir():
        fail(f"--out must be a directory (got existing file: '{out_arg}')")
        return None
    return out_dir


def normalize_bytes(data: bytes) -> bytes:
    """CRLF -> LF: make the bundle independent of the working tree's
    line-ending state (see the docstring; found via the v2.3.4 release
    comparison). All allowlisted files are text, so this is safe."""
    return data.replace(b"\r\n", b"\n")


def verify_bundle(bundle: Path, sources: list[tuple[Path, Path]]) -> list[str]:
    errs = []
    expected = {rel for rel, _ in sources}
    try:
        actual = {p.relative_to(bundle) for p in bundle.rglob("*") if p.is_file()}
    except OSError as exc:
        return [f"cannot scan bundle {bundle}: {exc}"]
    for rel in sorted(expected - actual):
        errs.append(f"missing from bundle: {rel}")
    for rel in sorted(actual - expected):
        errs.append(f"unexpected extra in bundle: {rel}")
    for rel, src in sources:
        f = bundle / rel
        if f.is_file():
            try:
                want = normalize_bytes(src.read_bytes())
            except OSError as exc:
                errs.append(f"cannot read source file {src.as_posix()}: {exc}")
                continue
            try:
                got = f.read_bytes()
            except OSError as exc:
                errs.append(f"cannot read bundle file {rel.as_posix()}: {exc}")
                continue
            if got != want:
                errs.append(f"not identical to normalized source: {rel}")
            if b"\r\n" in got:
                errs.append(f"CRLF survived normalization: {rel}")
    return errs


def _side_path(out_dir: Path, tag: str) -> Path:
    """Return an unused hidden sibling path inside out_dir (not created)."""
    base = f".{BUNDLE_NAME}.{tag}-{os.getpid()}"
    candidate = out_dir / base
    idx = 1
    while candidate.exists() or candidate.is_symlink():
        candidate = out_dir / f"{base}-{idx}"
        idx += 1
    return candidate


def _discard(path: Path) -> None:
    """Best-effort removal with brief retries for transient Windows locks."""
    last_error: OSError | None = None
    for attempt in range(5):
        try:
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
            return
        except OSError as exc:
            last_error = exc
            if attempt < 4:
                time.sleep(0.05)
    print(f"warning: could not remove temporary path {path}: {last_error}", file=sys.stderr)


def _drop_out_dir(out_dir: Path) -> None:
    """Remove out_dir only when it is empty (best effort)."""
    with contextlib.suppress(OSError):
        out_dir.rmdir()


def stage_bundle(out_dir: Path, sources: list[tuple[Path, Path]]) -> Path | None:
    """Build and verify the allowlist in a hidden staging dir inside out_dir.

    Refuses a symlink or non-directory at the final bundle path. Nothing is
    published here: on any copy/verify failure the staging dir is removed and
    the existing bundle (if any) is untouched.
    """
    bundle = out_dir / BUNDLE_NAME
    if bundle.is_symlink() or (bundle.exists() and not bundle.is_dir()):
        fail(f"refusing to replace non-directory bundle path: {bundle}")
        return None
    was_absent = not out_dir.exists()
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        fail(f"cannot prepare output directory {out_dir}: {exc}")
        return None
    try:
        stage = _side_path(out_dir, "tmp")
        stage.mkdir()
    except OSError as exc:
        if was_absent:
            _drop_out_dir(out_dir)
        fail(f"cannot prepare staging directory in {out_dir}: {exc}")
        return None
    for rel, src in sources:
        try:
            dst = stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(normalize_bytes(src.read_bytes()))
        except OSError as exc:
            _discard(stage)
            if was_absent:
                _drop_out_dir(out_dir)
            fail(f"cannot write bundle file {rel}: {exc}")
            return None
    errs = verify_bundle(stage, sources)
    if errs:
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        _discard(stage)
        if was_absent:
            _drop_out_dir(out_dir)
        fail("bundle verification failed")
        return None
    return stage


def publish_bundle(out_dir: Path, stage: Path) -> tuple[bool, Path | None]:
    """Swap the verified staging dir into <out>/harness-coding.

    Returns (ok, backup). On success backup holds the previous bundle (if any)
    and is discarded by the caller once every later step has committed. On
    failure the previous bundle is restored when possible.
    """
    bundle = out_dir / BUNDLE_NAME
    backup: Path | None = None
    if bundle.exists() or bundle.is_symlink():
        if bundle.is_symlink() or not bundle.is_dir():
            fail(f"refusing to replace non-directory bundle path: {bundle}")
            return False, None
        backup = _side_path(out_dir, "old")
        try:
            os.replace(bundle, backup)
        except OSError as exc:
            fail(f"cannot move existing bundle aside: {exc}")
            return False, None
    try:
        os.replace(stage, bundle)
    except OSError as exc:
        fail(f"cannot publish bundle: {exc}")
        if backup is not None:
            try:
                os.replace(backup, bundle)
            except OSError as restore_exc:
                fail(f"cannot restore previous bundle from {backup}: {restore_exc}")
            else:
                backup = None
        return False, backup
    return True, backup


def _zip_entries_from_sources(sources: list[tuple[Path, Path]]) -> list[tuple[str, bytes]]:
    """Canonical (archive name, bytes) list: codepoint order, not OS path order."""
    entries = [(f"{BUNDLE_NAME}/{rel.as_posix()}", normalize_bytes(src.read_bytes())) for rel, src in sources]
    entries.sort(key=lambda item: item[0])
    return entries


def _write_zip_entries(zf: zipfile.ZipFile, entries: list[tuple[str, bytes]]) -> None:
    for arc, data in entries:
        info = zipfile.ZipInfo(arc, date_time=ZIP_EPOCH)
        info.create_system = 3  # pin Unix (metadata identity)
        info.external_attr = 0o644 << 16
        # STORED, not DEFLATED: zlib deflate output varies across
        # platforms/zlib builds (empirical: v2.3.7 CI bfa9986c... vs
        # Windows e6f1a290..., same size, different bytes). A stored
        # entry is a raw copy + CRC32 -- deterministic by construction.
        info.compress_type = zipfile.ZIP_STORED
        zf.writestr(info, data)


def expected_zip_bytes(sources: list[tuple[Path, Path]]) -> bytes:
    """Deterministic release zip bytes for the normalized allowlist (no disk writes)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        _write_zip_entries(zf, _zip_entries_from_sources(sources))
    return buf.getvalue()


def write_zip(out_dir: Path, stage: Path, zip_stem: str) -> Path | None:
    """Write the release zip to a hidden temp sibling of the final zip.

    Returns the temp path; the caller atomically replaces the final zip after
    the bundle commits (or discards the temp file on failure).
    """
    zip_path = out_dir / f"{zip_stem}.zip"
    tmp: Path | None = None
    try:
        entries = [
            (f"{BUNDLE_NAME}/{p.relative_to(stage).as_posix()}", p.read_bytes())
            for p in stage.rglob("*")
            if p.is_file()
        ]
        entries.sort(key=lambda item: item[0])
        tmp = _side_path(out_dir, "zip")
        with zipfile.ZipFile(tmp, "w") as zf:
            _write_zip_entries(zf, entries)
    except OSError as exc:
        if tmp is not None:
            _discard(tmp)
        fail(f"cannot write release zip {zip_path}: {exc}")
        return None
    return tmp


def verify_zip(zip_path: Path, sources: list[tuple[Path, Path]]) -> list[str]:
    """Compare an existing release zip against the normalized allowlist.

    Checks entry set/order, per-entry bytes, pinned metadata (STORED,
    ZIP_EPOCH, create_system, external_attr, no extra fields), and finally the
    whole file bytes against a deterministic in-memory rebuild, so a
    re-compressed or re-timestamped zip with unchanged content is still drift.
    """
    if not zip_path.is_file():
        return [f"release zip missing: {zip_path}"]
    try:
        actual_bytes = zip_path.read_bytes()
    except OSError as exc:
        return [f"cannot read release zip {zip_path}: {exc}"]
    try:
        entries = _zip_entries_from_sources(sources)
        want_bytes = expected_zip_bytes(sources)
    except OSError as exc:
        return [f"cannot read source file for release zip verification: {exc}"]
    expected = dict(entries)
    errs: list[str] = []
    try:
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            actual = set(names)
            for name in sorted(set(expected) - actual):
                errs.append(f"missing from release zip: {name}")
            for name in sorted(actual - set(expected)):
                errs.append(f"unexpected extra in release zip: {name}")
            if len(names) != len(actual):
                errs.append("release zip contains duplicate entries")
            elif actual == set(expected) and names != list(expected):
                errs.append("release zip entries are not in canonical order")
            for info in zf.infolist():
                if info.compress_type != zipfile.ZIP_STORED:
                    errs.append(f"release zip entry is not STORED: {info.filename}")
                if info.date_time != ZIP_EPOCH:
                    errs.append(f"release zip entry timestamp is not pinned: {info.filename}")
                if info.create_system != 3:
                    errs.append(f"release zip entry create_system is not 3: {info.filename}")
                if info.external_attr != 0o644 << 16:
                    errs.append(f"release zip entry external_attr is not 0644: {info.filename}")
                if info.extra:
                    errs.append(f"release zip entry has extra metadata: {info.filename}")
            if zf.comment:
                errs.append("release zip has an archive comment")
            for name in sorted(set(expected) & actual):
                if zf.read(name) != expected[name]:
                    errs.append(f"release zip entry differs from normalized source: {name}")
    except (OSError, zipfile.BadZipFile) as exc:
        return [f"cannot read release zip {zip_path}: {exc}"]
    if not errs and actual_bytes != want_bytes:
        errs.append("release zip bytes differ from the deterministic rebuild")
    return errs


def check_dist(out_dir: Path, sources: list[tuple[Path, Path]], zip_stem: str, want_zip: bool) -> int:
    """Report whether dist/ is in sync with the normalized sources without writing."""
    errs: list[str] = []
    bundle = out_dir / BUNDLE_NAME
    if bundle.is_symlink() or not bundle.is_dir():
        errs.append(f"bundle missing or not a directory: {bundle}")
    else:
        errs.extend(verify_bundle(bundle, sources))
    if want_zip:
        errs.extend(verify_zip(out_dir / f"{zip_stem}.zip", sources))
    if errs:
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        fail("dist is out of date (re-run scripts/build-dist.py)")
        return 1
    print(f"OK dist up to date: {len(sources)} files")
    if want_zip:
        print(f"OK release zip up to date: {zip_stem}.zip")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="build the slim, installable skill bundle under dist/")
    ap.add_argument("--out", default="dist", help="output directory inside the repo (default: dist)")
    ap.add_argument("--no-zip", action="store_true", help="skip the release zip")
    ap.add_argument(
        "--zip-stem",
        default=None,
        help="override the zip file name (stem, '.zip' appended); default: harness-coding-v<version> from SKILL.md",
    )
    ap.add_argument(
        "--check",
        action="store_true",
        help="verify that <out>/harness-coding and the release zip already match the normalized sources (no writes)",
    )
    args = ap.parse_args(argv)

    if args.zip_stem is not None and (
        args.zip_stem in ("", ".", "..") or "/" in args.zip_stem or "\\" in args.zip_stem or "\x00" in args.zip_stem
    ):
        fail(f"--zip-stem must be a plain file name without path separators (got '{args.zip_stem}')")
        return 1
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
    if args.check:
        return check_dist(out_dir, sources, zip_stem, not args.no_zip)

    out_absent = not out_dir.exists()
    stage = stage_bundle(out_dir, sources)
    if stage is None:
        return 1
    zip_tmp: Path | None = None
    zip_path: Path | None = None
    backup: Path | None = None
    published = False
    ok = False
    try:
        if not args.no_zip:
            zip_path = out_dir / f"{zip_stem}.zip"
            zip_tmp = write_zip(out_dir, stage, zip_stem)
            if zip_tmp is None:
                return 1
        published, backup = publish_bundle(out_dir, stage)
        if not published:
            return 1
        stage = None  # moved to <out>/harness-coding
        if zip_tmp is not None and zip_path is not None:
            try:
                os.replace(zip_tmp, zip_path)
                zip_tmp = None
            except OSError as exc:
                fail(f"cannot publish release zip {zip_path}: {exc}")
                return 1
        ok = True
    finally:
        if stage is not None:
            _discard(stage)
        if zip_tmp is not None:
            _discard(zip_tmp)
        if published and not ok:
            new_bundle = out_dir / BUNDLE_NAME
            _discard(new_bundle)
            if backup is not None:
                try:
                    os.replace(backup, new_bundle)
                    backup = None
                except OSError as restore_exc:
                    fail(f"cannot restore previous bundle from {backup}: {restore_exc}")
        if ok and backup is not None:
            _discard(backup)
        if not ok and out_absent:
            _drop_out_dir(out_dir)

    total = sum(src.stat().st_size for _, src in sources)
    print(f"OK dist verified: {len(sources)} files, {total} bytes -> {out_dir / BUNDLE_NAME}")
    for rel, src in sources:
        print(f"  {rel.as_posix()}  ({src.stat().st_size} B)")
    if zip_path is not None:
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
