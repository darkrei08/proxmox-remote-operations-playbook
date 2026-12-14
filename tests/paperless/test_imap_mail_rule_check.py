"""Tests for benchmarks/imap_mail_rule_check.py pure helpers (#89 residual).

Stdlib unittest only. The Docker/IMAP runtime path is exercised by
running the script itself; these tests pin the synthetic EML builder and
the content-delta classifier so a regression cannot silently turn the
fixture into something else.
"""

import hashlib
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "benchmarks"))

import imap_mail_rule_check as m  # noqa: E402


class TestBuildEml(unittest.TestCase):
    def test_attachment_bytes_match_declared_text(self):
        _eml, attach = m.build_eml()
        self.assertEqual(attach.decode(), m.ATTACH_TEXT)
        self.assertEqual(
            hashlib.sha256(attach).hexdigest(), m.sha256(attach)
        )

    def test_eml_contains_attachment_filename_and_subject(self):
        eml, _attach = m.build_eml()
        self.assertIn(m.ATTACH_NAME.encode(), eml)
        self.assertIn(b"synthetic-89-imap-rule-check", eml)
        self.assertIn(b"synth@example.test", eml)

    def test_eml_is_deterministic(self):
        a, _ = m.build_eml()
        b, _ = m.build_eml()
        self.assertEqual(m.sha256(a), m.sha256(b))


class TestContentDelta(unittest.TestCase):
    def test_whitespace_only_delta_explained(self):
        d = m.content_delta("a b\nc\n", "a b c")
        self.assertTrue(d["whitespace_normalized_equal"])
        self.assertFalse(d["raw_equal"])
        self.assertEqual(d["delta"], 1)

    def test_real_difference_not_explained(self):
        d = m.content_delta("a b X", "a b c")
        self.assertFalse(d["whitespace_normalized_equal"])

    def test_exact_match(self):
        d = m.content_delta("abc", "abc")
        self.assertTrue(d["raw_equal"])
        self.assertEqual(d["delta"], 0)


if __name__ == "__main__":
    unittest.main()
