"""Tests for benchmarks/verify_ingestion_hashes_89.py pure logic (#89)."""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "benchmarks"))

import verify_ingestion_hashes_89 as v  # noqa: E402


def good_record():
    return {
        "attach_sha256": "a" * 64,
        "doc_checksums": {"api_versions_checksum": "a" * 64},
        "imap_pre_sha256": "b" * 64,
        "imap_post_sha256": "b" * 64,
        "uid": "1",
        "imap_post_flags": "1 (FLAGS (\\Seen) UID 1)",
        "checks": [{"name": "x", "pass": True}] * 17,
        "teardown_exit": 0,
        "leftover_containers": [],
    }


class TestCheckMailRecord(unittest.TestCase):
    def test_good_record_all_pass(self):
        self.assertTrue(all(ok for _n, ok in v.check_mail_record(good_record())))

    def test_attach_mismatch_fails(self):
        rec = good_record()
        rec["doc_checksums"]["api_versions_checksum"] = "c" * 64
        self.assertFalse(dict(v.check_mail_record(rec))[
            "mail: attachment sha == API versions checksum"])

    def test_retention_hash_mismatch_fails(self):
        rec = good_record()
        rec["imap_post_sha256"] = "c" * 64
        self.assertFalse(dict(v.check_mail_record(rec))[
            "mail: IMAP BODY.PEEK sha pre == post (retained byte-identical)"])

    def test_failed_runtime_check_fails(self):
        rec = good_record()
        rec["checks"][0] = {"name": "x", "pass": False}
        self.assertFalse(dict(v.check_mail_record(rec))[
            "mail: all recorded runtime checks pass"])


if __name__ == "__main__":
    unittest.main()
