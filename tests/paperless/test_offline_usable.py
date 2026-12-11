"""STAB-05 (#205): usable-offline profile static contract.

Stdlib unittest only. Proves the split-network intent in
compose.offline-usable.yaml: db/broker on the internal backend only,
webserver dual-homed (frontend for the loopback publish + backend
for data), update checks disabled. Runtime egress behaviour is
measured in the PR evidence, not asserted here: on this host the
webserver keeps DNS/NAT via frontend (documented residual), while
db/broker resolve nothing.
"""

import unittest
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
STACK = REPO_ROOT / "stacks" / "paperless"


def _load(name):
    return yaml.safe_load((STACK / name).read_text(encoding="utf-8"))


class TestOfflineUsable(unittest.TestCase):
    def setUp(self):
        self.doc = _load("compose.offline-usable.yaml")

    def test_backend_network_is_internal(self):
        self.assertTrue(self.doc["networks"]["backend"]["internal"])

    def test_db_and_broker_backend_only(self):
        for svc in ("db", "broker"):
            self.assertEqual(self.doc["services"][svc]["networks"], ["backend"])

    def test_webserver_dual_homed(self):
        nets = self.doc["services"]["webserver"]["networks"]
        self.assertEqual(sorted(nets), ["backend", "frontend"])

    def test_update_check_disabled(self):
        env = self.doc["services"]["webserver"]["environment"]
        self.assertEqual(env["PAPERLESS_ENABLE_UPDATE_CHECK"], "false")

    def test_default_network_not_redefined_internal(self):
        # The usable profile must not reuse the legacy trick of making
        # the default network internal (that kills the loopback port).
        self.assertNotIn("default", self.doc.get("networks", {}))

    def test_legacy_offline_profile_unchanged_contract(self):
        legacy = _load("compose.offline.yaml")
        self.assertTrue(legacy["networks"]["default"]["internal"])


if __name__ == "__main__":
    unittest.main()
