"""Static checks for the full APT pipeline compose layering (#63).

No Docker execution: parses the compose YAMLs as text and asserts the
wiring contract (tika/gotenberg backend-only, pinned digests, LLM
backend-only, webserver env). Live behaviour is proven by the
disposable run recorded in benchmarks/apt-full-stack-evidence.md.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STACK = ROOT / "stacks" / "paperless"


def read(name):
    return (STACK / name).read_text()


class AptFullStackTest(unittest.TestCase):
    def test_email_override_pins_and_env(self):
        t = read("compose.email.yaml")
        self.assertIn("apache/tika:3.3.1.0@sha256:", t)
        self.assertIn("gotenberg/gotenberg:8.38@sha256:", t)
        self.assertIn('PAPERLESS_TIKA_ENABLED: "1"', t)
        self.assertIn("PAPERLESS_TIKA_ENDPOINT: http://tika:9998", t)
        self.assertIn("PAPERLESS_TIKA_GOTENBERG_ENDPOINT: http://gotenberg:3000", t)
        self.assertNotRegex(t, r"(?m)^\s+ports:\s*$")

    def test_full_override_attaches_backend_only(self):
        t = read("compose.apt-full.yaml")
        for svc in ("tika", "gotenberg"):
            self.assertRegex(t, rf"(?m)^  {svc}:$")
        self.assertIn("- backend", t)
        self.assertNotRegex(t, r"(?m)^\s+ports:\s*$")
        self.assertNotIn("- frontend", t)

    def test_llm_backend_only(self):
        t = read("compose.apt-pipeline.yaml")
        self.assertIn("- backend", t)
        self.assertNotRegex(t, r"(?m)^\s+ports:\s*$")
        self.assertIn("LOCAL_LLM_API_KEY", t)

    def test_every_service_image_pinned(self):
        for name in ("compose.yaml", "compose.email.yaml"):
            for image in re.findall(r"image:\s*(\S+)", read(name)):
                self.assertIn("@sha256:", image, f"{name}: {image}")
            self.assertNotIn(":latest", image)


if __name__ == "__main__":
    unittest.main()
