"""STAB-01/STAB-02 regression tests for stacks/paperless (issues #201/#202).

Stdlib unittest only.

Static (always run):
- compose.yaml forwards PAPERLESS_ALLOWED_HOSTS with a loopback default
  and publishes the webserver on loopback only.
- no hardcoded container_name/hostname anywhere in stacks/paperless
  (multi-instance safety, STAB-02); image digest pins preserved.

Runtime (opt-in, skipped unless PAPERLESS_SMOKE_BASE_URL is set):
- permitted Host headers (localhost, 127.0.0.1) reach the login page 200;
- a rejected Host header gets HTTP 400 (Django DisallowedHost).
Run against a disposable project, never a persistent deployment:

    PAPERLESS_SMOKE_BASE_URL=http://127.0.0.1:18000 \\
        python3 -m unittest tests.paperless.test_allowed_hosts -v
"""

import os
import re
import unittest
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
STACK = REPO_ROOT / "stacks" / "paperless"
COMPOSE = STACK / "compose.yaml"


def _read(path):
    return path.read_text(encoding="utf-8")


class TestComposeStatic(unittest.TestCase):
    def test_allowed_hosts_forwarded_with_loopback_default(self):
        text = _read(COMPOSE)
        self.assertRegex(
            text,
            r"PAPERLESS_ALLOWED_HOSTS:\s*\$\{PAPERLESS_ALLOWED_HOSTS:-localhost,127\.0\.0\.1\}",
        )

    def test_env_example_documents_allowed_hosts(self):
        text = _read(STACK / ".env.example")
        self.assertIn("PAPERLESS_ALLOWED_HOSTS=localhost,127.0.0.1", text)

    def test_webserver_published_on_loopback_only(self):
        text = _read(COMPOSE)
        self.assertIn('"127.0.0.1:${PAPERLESS_PORT:-8000}:8000"', text)

    def test_no_hardcoded_container_names(self):
        for path in sorted(STACK.glob("compose*.yaml")):
            text = _read(path)
            self.assertNotIn("container_name:", text, path.name)
            self.assertNotIn("hostname:", text, path.name)

    def test_digest_pins_preserved(self):
        text = _read(COMPOSE)
        images = re.findall(r"image:\s*(\S+)", text)
        self.assertEqual(len(images), 3)
        for image in images:
            self.assertIn("@sha256:", image, image)
            self.assertNotIn(":latest", image, image)


def _get_with_host(base, host):
    req = urllib.request.Request(
        base.rstrip("/") + "/accounts/login/", headers={"Host": host}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "ignore")


@unittest.skipUnless(
    os.environ.get("PAPERLESS_SMOKE_BASE_URL"),
    "set PAPERLESS_SMOKE_BASE_URL to a disposable stack base URL",
)
class TestAllowedHostsRuntime(unittest.TestCase):
    def setUp(self):
        self.base = os.environ["PAPERLESS_SMOKE_BASE_URL"]

    def test_permitted_hosts_reach_login(self):
        for host in ("localhost:18000", "127.0.0.1:18000"):
            status, body = _get_with_host(self.base, host)
            self.assertEqual(status, 200, host)
            self.assertIn("Paperless-ngx sign in", body, host)

    def test_rejected_host_gets_400(self):
        status, _ = _get_with_host(self.base, "evil.example:18000")
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
