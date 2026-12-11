"""STAB-04 (#204): guarded_restore.sh refuses before importing.

Stdlib unittest only. The wrapper must run restore_guard.py check
first and only reach document_importer after ALLOW; every refusal
class must leave the importer unrun (observed via --dry-run plus a
fake PAPERLESS_DIR whose importer writes a marker if ever executed).
"""

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WRAPPER = REPO_ROOT / "stacks" / "paperless" / "guarded_restore.sh"
GUARD = REPO_ROOT / "stacks" / "paperless" / "restore_guard.py"


class TestGuardedRestore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.export = root / "export"
        self.export.mkdir()
        (self.export / "manifest.json").write_text("[]\n", encoding="utf-8")
        self.fake = root / "paperless"
        (self.fake / "src").mkdir(parents=True)
        self.marker = root / "importer-ran"
        # fake guard: real restore_guard.py copied in
        (self.fake / "restore_guard.py").write_bytes(GUARD.read_bytes())
        # fake manage.py: any importer invocation creates the marker
        (self.fake / "src" / "manage.py").write_text(
            "import sys,pathlib\n"
            "pathlib.Path(sys.argv[0]).with_name('ran').write_text('ran')\n"
            "print('FAKE IMPORTER RAN')\n",
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["PAPERLESS_DIR"] = str(self.fake)
        self.base_env = env

    def tearDown(self):
        self.tmp.cleanup()

    def run_wrapper(self, *args):
        return subprocess.run(
            ["bash", str(WRAPPER), *args],
            capture_output=True, text=True, timeout=120, env=self.base_env,
        )

    def stamp(self, dep="deploy-a"):
        r = subprocess.run(
            [sys.executable, str(GUARD), "stamp", "--export-dir",
             str(self.export), "--deployment-id", dep],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def importer_ran(self):
        return (self.fake / "src" / "ran").exists()

    def test_cross_deployment_refused_importer_not_run(self):
        self.stamp("deploy-a")
        proc = self.run_wrapper(str(self.export), "deploy-b", "0")
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertFalse(self.importer_ran())

    def test_non_empty_target_refused_importer_not_run(self):
        self.stamp("deploy-a")
        proc = self.run_wrapper(str(self.export), "deploy-a", "5")
        self.assertEqual(proc.returncode, 4, proc.stdout + proc.stderr)
        self.assertFalse(self.importer_ran())

    def test_hash_mismatch_refused_importer_not_run(self):
        self.stamp("deploy-a")
        (self.export / "manifest.json").write_text("[1]\n", encoding="utf-8")
        proc = self.run_wrapper(str(self.export), "deploy-a", "0")
        self.assertEqual(proc.returncode, 6, proc.stdout + proc.stderr)
        self.assertFalse(self.importer_ran())

    def test_missing_stamp_refused_importer_not_run(self):
        proc = self.run_wrapper(str(self.export), "deploy-a", "0")
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertFalse(self.importer_ran())

    def test_allow_then_importer_runs(self):
        self.stamp("deploy-a")
        proc = self.run_wrapper(str(self.export), "deploy-a", "0")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(self.importer_ran())

    def test_dry_run_allows_without_importer(self):
        self.stamp("deploy-a")
        proc = self.run_wrapper(str(self.export), "deploy-a", "0", "--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("dry-run", proc.stdout)
        self.assertFalse(self.importer_ran())

    def test_wrapper_is_executable_and_shell_valid(self):
        self.assertTrue(os.access(WRAPPER, os.X_OK))
        r = subprocess.run(["bash", "-n", str(WRAPPER)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(stat.S_IXUSR & WRAPPER.stat().st_mode)


if __name__ == "__main__":
    unittest.main()
