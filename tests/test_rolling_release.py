"""Exercise rolling release ordering without changing GitHub state."""

import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path


class RollingReleaseTests(unittest.TestCase):
    def setUp(self):
        script = Path(__file__).resolve().parents[1] / "scripts/release-rolling.py"
        self.publish = runpy.run_path(str(script))["publish"]
        self.calls = []
        self.remote = "123456789"
        self.fail_upload = False
        self.assets = {"harness-coding-main-abcdefg.zip", "other.zip"}
        self.publish.__globals__["command"] = self.command

    def command(self, *args, check=True):
        import json

        self.calls.append(args)
        output = ""
        if args[0] == "git":
            output = f"{self.remote}\trefs/heads/main\n"
        elif args[2] == "view":
            output = json.dumps({"assets": [{"name": asset} for asset in self.assets]})
        elif args[2] == "upload":
            if self.fail_upload:
                raise subprocess.CalledProcessError(1, args)
            self.assets.add(Path(args[4]).name)
        elif args[2] == "delete-asset":
            self.assets.remove(args[4])
        return subprocess.CompletedProcess(args, 0, output, "")

    def test_superseded_run_leaves_release_untouched(self):
        self.publish("old", Path("unused"))
        self.assertEqual([call[0] for call in self.calls], ["git"])

    def test_upload_failure_preserves_old_asset(self):
        self.fail_upload = True
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "harness-coding-main-1234567.zip"
            bundle.write_bytes(b"bundle")
            with self.assertRaises(subprocess.CalledProcessError):
                self.publish(self.remote, bundle)
        self.assertIn("harness-coding-main-abcdefg.zip", self.assets)
        self.assertEqual([call[2] for call in self.calls[1:]], ["view", "upload"])

    def test_upload_and_notes_precede_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "harness-coding-main-1234567.zip"
            bundle.write_bytes(b"bundle")
            self.publish(self.remote, bundle)
        self.assertEqual(self.assets, {"harness-coding-main-1234567.zip", "other.zip"})
        self.assertEqual([call[2] for call in self.calls[1:]], ["view", "upload", "view", "edit", "delete-asset"])
