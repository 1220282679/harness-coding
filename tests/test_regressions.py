"""Regression tests for filesystem operations and CLI integration."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from hc import artifacts, flow, journal, validate


class EvidenceTests(unittest.TestCase):
    def test_strict_gates_block_close_until_latest_matching_records_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slug = root / "specs/journal-ok"
            shutil.copytree(ROOT / "fixtures/journal-ok/specs/journal-ok", slug)
            spec = slug / "spec.md"
            original = spec.read_text(encoding="utf-8")
            tasks = slug / "tasks.md"
            task_text = tasks.read_text(encoding="utf-8").replace(
                "verify: echo ok", "verify[lint]: echo lint; verify: echo ok"
            )
            tasks.write_text(task_text, encoding="utf-8")

            def record(gate, cmd, status):
                journal.append_record(
                    slug / "evidence.jsonl", ts="2026-12-27T12:00:00Z", slug="journal-ok",
                    task="T1", gate=gate, cmd=cmd, exit_code=status, out_sha="0" * 64, head="",
                )

            def expect(blocker):
                self.assertTrue(any(blocker in error for error in validate.validate(slug, root)))
                projection = flow.project(slug, root)
                self.assertIsNotNone(projection)
                self.assertEqual(projection.node, "execute")
                self.assertEqual(projection.exit_code, 1)

            self.assertEqual(validate.validate(slug, root), [])
            spec.write_text(original.replace("Evidence: journal", "Evidence: journal\nQuality-Gates: strict"),
                            encoding="utf-8")
            expect("no journal evidence for T1 gate lint")
            record("lint", "echo lint", 0)
            self.assertEqual(validate.validate(slug, root), [])
            record("lint", "echo lint", 1)
            expect("last journal record failed for T1 gate lint")
            record("lint", "echo stale", 0)
            expect("T1 verify command changed; rerun lint gate")
            record("lint", "echo lint", 0)
            self.assertEqual(validate.validate(slug, root), [])
            self.assertEqual(flow.project(slug, root).node, "close")
            tasks.write_text(task_text.replace("verify[lint]: echo lint", "verify[build]: echo build"),
                             encoding="utf-8")
            expect("no journal evidence for T1 gate build")
            record("build", "echo build", 0)
            self.assertEqual(validate.validate(slug, root), [])
            tasks.write_text(task_text.replace("verify[lint]: echo lint", "verify[lint]: "),
                             encoding="utf-8")
            expect("T1 is checked but registers no verify command for gate lint")
            tasks.write_text(task_text.replace("verify[lint]: echo lint", "verify[lint]: echo lint; GATE-NA(lint)"),
                             encoding="utf-8")
            spec.write_text(spec.read_text(encoding="utf-8") + "\n## Gate Exemptions\n- GATE-NA(lint): T1 only\n",
                            encoding="utf-8")
            expect("T1 registers lint and also declares GATE-NA(lint)")
            tasks.write_text(task_text.replace("verify[lint]: echo lint", "GATE-NA(lint)"), encoding="utf-8")
            self.assertEqual(validate.validate(slug, root), [])

    def test_strict_mode_requires_a_valid_full_journal_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slug = root / "specs/journal-ok"
            shutil.copytree(ROOT / "fixtures/journal-ok/specs/journal-ok", slug)
            spec = slug / "spec.md"
            original = spec.read_text(encoding="utf-8")
            for headers, message in (
                ("Quality-Gates: strict", "Quality-Gates: strict requires Evidence: journal"),
                ("Evidence: journal\nQuality-Gates: stric", "unknown Quality-Gates"),
                ("Evidence: journal\nQuality-Gates:", "unknown Quality-Gates"),
            ):
                spec.write_text(original.replace("Evidence: journal", headers), encoding="utf-8")
                self.assertTrue(any(message in e for e in validate.validate(slug, root)))
                self.assertEqual(flow.project(slug, root).node, "draft")
            intent = root / "specs/standard"
            intent.mkdir()
            (intent / "intent.md").write_text(
                "Intent: Work\nVerify: echo ok\nQuality-Gates: strict\n- [ ] T1 (AC-1): work\n", encoding="utf-8"
            )
            self.assertTrue(any("Quality-Gates: not supported in intent.md" in e
                                for e in validate.validate(intent, root)))

    def test_test_evidence_follows_registered_command_and_last_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slug = root / "specs/journal-ok"
            shutil.copytree(ROOT / "fixtures/journal-ok/specs/journal-ok", slug)
            tasks = slug / "tasks.md"
            tasks.write_text(tasks.read_text(encoding="utf-8").replace("echo ok", "echo current"), encoding="utf-8")
            self.assertTrue(any("verify command changed" in error for error in validate.validate(slug, root)))
            path = slug / "evidence.jsonl"
            for exit_code in (0, 1):
                journal.append_record(
                    path, ts="2026-12-27T12:00:00Z", slug="journal-ok", task="T1",
                    gate="test", cmd="echo current", exit_code=exit_code, out_sha="0" * 64, head="",
                )
                self.assertEqual(bool(validate.validate(slug, root)), bool(exit_code))

    def test_cdd_rejects_orphan_and_changed_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "cdd-ok"
            shutil.copytree(ROOT / "fixtures/cdd-ok", root)
            slug = root / "specs/cdd-ok"
            path = slug / "evidence.jsonl"
            source = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            for change in ({"task": "T9"}, {"cmd": "echo unrelated"}, {"exit": 1}, {}):
                with self.subTest(change=change):
                    records = [record | change if record["gate"] == "contract" else record for record in source]
                    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
                    self.assertEqual(bool(validate.validate(slug, root)), bool(change))

    def test_old_red_cannot_validate_new_test_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slug = root / "specs/tdd-ok"
            shutil.copytree(ROOT / "fixtures/tdd-ok/specs/tdd-ok", slug)
            path = slug / "evidence.jsonl"
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            records[0]["cmd"] = "echo old test"
            path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
            self.assertTrue(any("no failing test record before green" in e for e in validate.validate(slug, root)))


class ReportTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"), "git is required")
    def test_report_uses_artifact_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            caller = root / "caller"
            target = root / "target"
            for repo, name in ((caller, "caller.txt"), (target, "target.txt")):
                repo.mkdir()
                for args in (
                    ["init", "-q"],
                    [
                        "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "base", "--allow-empty",
                    ],
                ):
                    subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True)
                (repo / name).write_text("working tree change", encoding="utf-8")
                subprocess.run(["git", "add", name], cwd=repo, capture_output=True, check=True)
            slug = target / "specs/journal-ok"
            shutil.copytree(ROOT / "fixtures/journal-ok/specs/journal-ok", slug)
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/derive-report.py"), str(slug), "--base", "HEAD"],
                cwd=caller, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("target.txt", result.stdout)
            self.assertNotIn("caller.txt", result.stdout)


class ReviewTests(unittest.TestCase):
    def test_markdown_heading_variants_block_close(self):
        for heading in ("  ## Review", "##  Review", "## Review ##"):
            with self.subTest(heading=heading), tempfile.TemporaryDirectory() as tmp:
                slug = Path(tmp) / "journal-ok"
                shutil.copytree(ROOT / "fixtures/journal-ok/specs/journal-ok", slug)
                path = slug / "tasks.md"
                original = path.read_text(encoding="utf-8")
                for status, code in (("open|blocker", 1), ("resolved", 0)):
                    path.write_text(f"{original}\n{heading}\n- R1 [{status}]: must fix\n", encoding="utf-8")
                    for mode in ([], ["--flow"], ["--require-close"]):
                        result = subprocess.run(
                            [sys.executable, str(ROOT / "scripts/artifact-check.py"), *mode, str(slug)],
                            capture_output=True, text=True, check=False,
                        )
                        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                        if code:
                            self.assertIn("R1 open blocker", result.stdout + result.stderr)

    def test_require_close_distinguishes_a_valid_pending_plan_from_delivery(self):
        checker = ROOT / "scripts/artifact-check.py"
        with tempfile.TemporaryDirectory() as tmp:
            slug = Path(tmp) / "specs" / "example"
            slug.mkdir(parents=True)
            intent = slug / "intent.md"
            pending = "Intent: Check the baseline\nVerify: echo ok\n\n- [ ] T1 (AC-1): check; verify: echo ok\n"
            intent.write_text(pending, encoding="utf-8")
            for mode, status in (([], 0), (["--flow"], 0), (["--require-close"], 1)):
                result = subprocess.run(
                    [sys.executable, str(checker), *mode, str(slug)], capture_output=True, text=True, check=False
                )
                self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                if mode:
                    self.assertIn("node: execute", result.stdout)
            intent.write_text(pending.replace("[ ]", "[x]").replace("; verify: echo ok", "; Output: ok"), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(checker), "--require-close", str(slug)], capture_output=True, text=True, check=False
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("node: close", result.stdout)


class MigrationTests(unittest.TestCase):
    @staticmethod
    def run_migration(slug):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts/artifact-check.py"), "--migrate", str(slug)],
            capture_output=True, text=True, check=False,
        )

    def test_invalid_utf8_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            slug = Path(tmp)
            path = slug / "intent.md"
            original = b"Intent: example\nVerify: echo ok\n- [ ] T1 (AC-1): test; GATE-NA(lint)\n\xff\n"
            path.write_bytes(original)
            result = self.run_migration(slug)
            self.assertEqual(result.returncode, 1)
            self.assertIn("cannot read", result.stderr)
            self.assertEqual(path.read_bytes(), original)

    def test_inert_insert_is_rejected_without_writing(self):
        for ending in (b"<!-- note\n", b"~~~\n"):
            with self.subTest(ending=ending), tempfile.TemporaryDirectory() as tmp:
                slug = Path(tmp)
                path = slug / "intent.md"
                original = b"Intent: example\nVerify: echo ok\n- [ ] T1 (AC-1): test; GATE-NA(lint)\n" + ending
                path.write_bytes(original)
                for _ in range(2):
                    result = self.run_migration(slug)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("would be inactive", result.stderr)
                    self.assertEqual(path.read_bytes(), original)

    def test_failed_replace_preserves_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            slug = Path(tmp)
            path = slug / "intent.md"
            original = b"Intent: example\nVerify: echo ok\n- [ ] T1 (AC-1): test; GATE-NA(lint)\n"
            path.write_bytes(original)
            with patch("os.replace", side_effect=OSError("simulated write error")):
                with self.assertRaisesRegex(artifacts.MigrationError, "cannot write"):
                    artifacts.migrate_chain(slug)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(slug.iterdir()), [path])


class JournalTests(unittest.TestCase):
    def test_gate_appends_to_existing_journal(self):
        for ending in (None, b"", b"\n", b"\r\n"):
            with self.subTest(ending=ending), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                shutil.copytree(ROOT / "fixtures/journal-ok/specs", root / "specs")
                slug = root / "specs/journal-ok"
                path = slug / "evidence.jsonl"
                original = path.read_bytes().rstrip(b"\r\n") + ending if ending is not None else b""
                path.write_bytes(original)
                for count in (1, 2):
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "scripts/artifact-check.py"), "--run-gate", str(slug), "T1", "test"],
                        cwd=root, capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue(path.read_bytes().startswith(original))
                    records, errors = journal.read_records(path, expected_slug="journal-ok")
                    self.assertEqual(errors, [])
                    self.assertEqual(len(records), count + int(ending is not None))
                    self.assertEqual(validate.validate(slug, root), [])
