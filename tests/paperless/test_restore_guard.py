"""Tests for stacks/paperless/restore_guard.py (issue #92 residual).

Stdlib unittest only. Covers CLI exit codes: ALLOW only for a stamped
same-deployment restore into an empty target; cross-deployment,
non-empty target, and missing/ambiguous metadata all refuse.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "stacks" / "paperless" / "restore_guard.py"


class TestRestoreGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.export = Path(self.tmp.name) / "export"
        self.export.mkdir()
        (self.export / "manifest.json").write_text("[]\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            capture_output=True, text=True, timeout=60,
        )

    def stamp(self, deployment_id="deploy-a", *extra):
        return self.run_cli("stamp", "--export-dir", str(self.export),
                            "--deployment-id", deployment_id, *extra)

    def check(self, target="deploy-a", count="0"):
        args = ["check", "--export-dir", str(self.export),
                "--target-deployment-id", target]
        if count is not None:
            args += ["--target-doc-count", count]
        return self.run_cli(*args)

    def test_same_deployment_empty_target_allowed(self):
        self.assertEqual(self.stamp().returncode, 0)
        proc = self.check()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("ALLOW", proc.stdout)

    def test_cross_deployment_refused(self):
        self.assertEqual(self.stamp().returncode, 0)
        proc = self.check(target="deploy-b")
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertIn("cross_deployment", proc.stdout)

    def test_non_empty_target_refused(self):
        self.assertEqual(self.stamp().returncode, 0)
        proc = self.check(count="3")
        self.assertEqual(proc.returncode, 4, proc.stdout + proc.stderr)
        self.assertIn("target_not_empty", proc.stdout)

    def test_missing_sidecar_refused(self):
        proc = self.check()
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("REFUSE", proc.stdout)

    def test_ambiguous_sidecar_refused(self):
        (self.export / ".deployment-id").write_text(
            "deploy-a\ndeploy-b\n", encoding="utf-8")
        self.assertEqual(self.check().returncode, 2)

    def test_ambiguous_target_count_refused(self):
        self.assertEqual(self.stamp().returncode, 0)
        self.assertEqual(self.check(count=None).returncode, 2)
        self.assertEqual(self.check(count="-1").returncode, 2)

    def test_restamp_different_id_refused_without_flag(self):
        self.assertEqual(self.stamp().returncode, 0)
        before = (self.export / ".deployment-id").read_text(encoding="utf-8")
        proc = self.stamp("deploy-b")
        self.assertEqual(proc.returncode, 5, proc.stdout + proc.stderr)
        self.assertIn("restamp_refused", proc.stdout)
        self.assertEqual(
            (self.export / ".deployment-id").read_text(encoding="utf-8"), before)
        self.assertEqual(self.check().returncode, 0)

    def test_restamp_different_id_allowed_with_force_flag(self):
        self.assertEqual(self.stamp().returncode, 0)
        proc = self.stamp("deploy-b", "--force-restamp")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.check(target="deploy-b").returncode, 0)
        self.assertEqual(self.check(target="deploy-a").returncode, 3)

    def test_tampered_set_file_modified_refused_at_check(self):
        self.assertEqual(self.stamp().returncode, 0)
        (self.export / "manifest.json").write_text("{tampered}\n", encoding="utf-8")
        proc = self.check()
        self.assertEqual(proc.returncode, 6, proc.stdout + proc.stderr)
        self.assertIn("hash_mismatch", proc.stdout)

    def test_tampered_set_file_added_refused_at_check(self):
        self.assertEqual(self.stamp().returncode, 0)
        (self.export / "extra.txt").write_text("added\n", encoding="utf-8")
        proc = self.check()
        self.assertEqual(proc.returncode, 6, proc.stdout + proc.stderr)
        self.assertIn("hash_mismatch", proc.stdout)

    def test_restamp_same_id_updates_hash(self):
        self.assertEqual(self.stamp().returncode, 0)
        (self.export / "manifest.json").write_text("[1]\n", encoding="utf-8")
        self.assertEqual(self.check().returncode, 6)
        self.assertEqual(self.stamp().returncode, 0)
        self.assertEqual(self.check().returncode, 0)

    def test_stamp_requires_manifest_and_valid_id(self):
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        proc = self.run_cli("stamp", "--export-dir", str(empty),
                            "--deployment-id", "deploy-a")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(self.stamp("bad id!").returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
