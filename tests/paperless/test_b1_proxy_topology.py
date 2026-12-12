"""STAB-05 B1 (#205): static/render checks for compose.b1-proxy.yaml.

Render tests use docker compose config with .env.example
placeholders only and skip when docker is unavailable.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STACK = ROOT / "stacks" / "paperless"


def render(files):
    env = {k: v for k, v in os.environ.items()
           if k not in ("PAPERLESS_CONSUME_DIR", "COMPOSE_PROJECT_NAME")}
    cmd = ["docker", "compose", "-p", "b1test",
           "--env-file", str(STACK / ".env.example")]
    for name in files:
        cmd += ["-f", str(STACK / name)]
    cmd += ["config", "--format", "json"]
    result = subprocess.run(cmd, capture_output=True, text=True,
                            timeout=180, env=env, cwd=str(STACK))
    assert result.returncode == 0, result.stderr[:500]
    return json.loads(result.stdout)


class B1ConfTest(unittest.TestCase):
    def test_fixed_upstream_only(self):
        conf = (STACK / "nginx-b1.conf").read_text(encoding="utf-8")
        self.assertIn("proxy_pass http://webserver:8000;", conf)
        for line in conf.splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                self.assertFalse(stripped.startswith("resolver"), line)
        self.assertNotIn("proxy_pass $", conf)
        self.assertNotIn("proxy_http_version 1.0", conf)


@unittest.skipUnless(shutil.which("docker"), "docker compose unavailable")
class B1RenderTest(unittest.TestCase):
    def test_b1_topology(self):
        config = render(["compose.yaml", "compose.b1-proxy.yaml"])
        services = config["services"]
        self.assertEqual(set(services["webserver"]["networks"]), {"backend"})
        self.assertNotIn("ports", services["webserver"])
        self.assertEqual(set(services["db"]["networks"]), {"backend"})
        self.assertEqual(set(services["broker"]["networks"]), {"backend"})
        self.assertTrue(config["networks"]["backend"]["internal"])
        proxy = services["ingress-proxy"]
        self.assertEqual(set(proxy["networks"]), {"backend", "frontend"})
        ports = proxy["ports"]
        self.assertEqual(len(ports), 1)
        self.assertEqual(ports[0]["host_ip"], "127.0.0.1")
        caps_add = set(proxy.get("cap_add") or [])
        self.assertLessEqual(caps_add, {"CHOWN", "SETGID", "SETUID"})
        self.assertIn("ALL", proxy.get("cap_drop") or [])
        volumes = [v.get("source", "") for v in proxy.get("volumes") or []]
        self.assertFalse(any("docker.sock" in s for s in volumes))

    def test_b1_with_apt_full_keeps_services_backend_only(self):
        config = render(["compose.yaml", "compose.b1-proxy.yaml",
                         "compose.email.yaml", "compose.apt-full.yaml"])
        services = config["services"]
        for name in ("tika", "gotenberg", "webserver"):
            self.assertEqual(set(services[name]["networks"]), {"backend"},
                             name)


if __name__ == "__main__":
    unittest.main()
