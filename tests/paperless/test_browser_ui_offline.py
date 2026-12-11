"""Static/rerunnable checks for the #92 offline browser-UI item.

No stack, network or browser is required: these tests assert the
compose config that the 2026-12-11 LIVE RUN executed (offline flag,
internal network, digest pin, profile-a limits) and that the
evidence doc classifies the browser execution honestly. The live
browser proof itself is recorded in
benchmarks/backup-restore-evidence.md; it is not re-run here.
"""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
STACK = REPO_ROOT / "stacks" / "paperless"
EVIDENCE = REPO_ROOT / "benchmarks" / "backup-restore-evidence.md"


def read(path):
    return path.read_text(encoding="utf-8")


class TestOfflineConfigText(unittest.TestCase):
    def test_offline_override_disables_update_check(self):
        text = read(STACK / "compose.offline.yaml")
        self.assertRegex(
            text, r"PAPERLESS_ENABLE_UPDATE_CHECK:\s*\"false\"")
        self.assertNotRegex(
            text, r"PAPERLESS_ENABLE_UPDATE_CHECK:\s*\"true\"")

    def test_offline_override_internal_network(self):
        text = read(STACK / "compose.offline.yaml")
        self.assertRegex(text, r"internal:\s*true")

    def test_base_image_digest_pinned(self):
        text = read(STACK / "compose.yaml")
        self.assertRegex(text, r"paperless-ngx:3\.5\.1@sha256:[0-9a-f]{64}")

    def test_profile_a_limits_present(self):
        text = read(STACK / "compose.profile-a.yaml")
        for limit in ("3072m", "1024m", "256m"):
            self.assertIn(limit, text)


@unittest.skipUnless(shutil.which("docker"), "docker not available")
class TestComposeRender(unittest.TestCase):
    def test_rendered_config_carries_flag_and_internal(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / "render.env"
            env_file.write_text(
                "PAPERLESS_SECRET_KEY=test-secret-not-real\n"
                "POSTGRES_PASSWORD=test-db-not-real\n"
                "PAPERLESS_DBPASS=test-db-not-real\n"
                "PAPERLESS_PORT=18084\n"
                "PAPERLESS_URL=http://paperless.local:8000\n",
                encoding="utf-8")
            proc = subprocess.run(
                ["docker", "compose", "-p", "paperless-r92ui-test",
                 "--env-file", str(env_file),
                 "-f", str(STACK / "compose.yaml"),
                 "-f", str(STACK / "compose.profile-a.yaml"),
                 "-f", str(STACK / "compose.offline.yaml"),
                 "config"],
                capture_output=True, text=True, timeout=120, cwd=STACK)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn('PAPERLESS_ENABLE_UPDATE_CHECK: "false"', proc.stdout)
            self.assertRegex(proc.stdout, r"internal:\s*true")
            # profile-a rendered mem_limit bytes: 3072m / 1024m / 256m
            for rendered in ("3221225472", "1073741824", "268435456"):
                self.assertIn(rendered, proc.stdout)


class TestEvidenceClassification(unittest.TestCase):
    def test_addendum_separates_live_and_static(self):
        text = read(EVIDENCE)
        self.assertIn("Browser UI execution addendum 2026-12-11", text)
        self.assertIn("LIVE RUN", text)
        self.assertIn("STATIC/RERUNNABLE", text)
        # Honesty label: real headless Chromium over CDP, not bundle-only.
        self.assertRegex(text, r"headless Chromium")
        self.assertRegex(text, r"CDP_EXIT=0")
        self.assertRegex(text, r"GITHUB_OR_UPDATECHECK_REQUESTS \[\]")


if __name__ == "__main__":
    unittest.main(verbosity=2)
