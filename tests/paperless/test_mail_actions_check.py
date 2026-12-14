"""Static tests for benchmarks/mail_actions_check.py (#89 residual actions).

Stdlib unittest only. Pins the pure parts: per-action EML builder, rule
payload shapes for delete/move/flag/mark-read (given model choices in the
shape discovered from Paperless 3.5.1), and the snapshot verdict logic.
The Docker/IMAP runtime path is exercised by running the script itself.
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "benchmarks"))

import mail_actions_check as m  # noqa: E402

# Shape mirroring discover_extended() output on Paperless 3.5.1
# (labels/fields verified in the delete run of mail_actions_check.py).
RULE_FIELDS = [
    ["folder", []],
    ["action", [["1", "Delete"], ["2", "Move to specified folder"],
                ["3", "Mark as read, don't process read mails"],
                ["4", "Flag the mail, don't process flagged mails"],
                ["5", "Tag the mail with specified tag, don't process tagged mails"]]],
    ["attachment_type", [["1", "Only process attachments."],
                         ["2", "Process all files, including 'inline' attachments."]]],
    ["consumption_scope", [["1", "Only process attachments."],
                           ["2", "Process full Mail as .eml"]]],
    ["action_parameter", []],
    ["assign_tags", []],
]
ALLOWED = {"name", "account", "folder", "action", "maximum_age",
           "attachment_type", "consumption_scope", "action_parameter",
           "assign_tags"}


def payload_for(action, tag_name=None):
    field, value, label = m.find_action_choice(RULE_FIELDS, action)
    return m.build_rule_payload(action, RULE_FIELDS, ALLOWED, 7,
                                field, value, label, tag_name=tag_name)


class TestEmlForAction(unittest.TestCase):
    def test_distinct_deterministic_fixtures(self):
        for action in m.ACTIONS:
            eml, attach, name = m.eml_for_action(action)
            self.assertIn(name.encode(), eml)
            self.assertIn(f"synthetic-89-mail-action-{action}".encode(), eml)
            self.assertEqual(m.sha256(attach), m.sha256(m.eml_for_action(action)[1]))
            self.assertEqual(attach.decode().splitlines()[0],
                             f"Synthetic attachment for issue 89 mail-action check ({action}).")


class TestRulePayloadShapes(unittest.TestCase):
    def test_delete_payload(self):
        p = payload_for("delete")
        self.assertEqual(p["action"], 1)
        self.assertEqual(p["folder"], "INBOX")
        self.assertEqual(p["attachment_type"], 1)
        self.assertEqual(p["consumption_scope"], 1)
        self.assertNotIn("action_parameter", p)

    def test_move_payload_sets_target_folder(self):
        p = payload_for("move")
        self.assertEqual(p["action"], 2)
        self.assertEqual(p["action_parameter"], "Archive")

    def test_flag_prefers_flag_over_tag(self):
        field, value, label = m.find_action_choice(RULE_FIELDS, "flag")
        self.assertEqual(value, 4)
        self.assertIn("Flag", label)
        p = payload_for("flag", tag_name="synth89tag")
        self.assertEqual(p["action"], 4)
        self.assertNotIn("action_parameter", p)  # \\Flagged needs no parameter

    def test_tag_payload_sets_keyword_parameter(self):
        p = payload_for("tag", tag_name="synth89tag")
        self.assertEqual(p["action"], 5)
        self.assertEqual(p["action_parameter"], "synth89tag")

    def test_mark_read_payload(self):
        self.assertEqual(payload_for("mark-read")["action"], 3)

    def test_payload_filtered_to_allowed_plus_core(self):
        p = payload_for("move")
        self.assertLessEqual(set(p), ALLOWED | {"action"})
        self.assertNotIn("password", p)

    def test_tag_fallback_shape(self):
        # If a future version drops the flag action, flag falls back to tag.
        fields = [["action", [["5", "Tag the mail with specified tag"]]]]
        field, value, label = m.find_action_choice(fields, "flag")
        self.assertEqual(value, 5)
        extra = m.rule_extras("flag", label, {"action_parameter"},
                              tag_name="synth89tag")
        self.assertEqual(extra, {"action_parameter": "synth89tag"})


PRE = {"INBOX": [{"uid": "1", "flags": "", "sha256": "abc"}], "Archive": []}
GONE = {"INBOX": [], "Archive": []}


class TestEvaluateAction(unittest.TestCase):
    def test_delete_passes_only_when_gone(self):
        ok, _ = m.evaluate_action("delete", "Delete", PRE, GONE, True, True)
        self.assertTrue(ok)
        ok, reasons = m.evaluate_action("delete", "Delete", PRE, PRE, True, True)
        self.assertFalse(ok)  # surprising retention is recorded, not hidden
        self.assertTrue(any("still present" in r for r in reasons))

    def test_move_passes_when_identical_in_target(self):
        post = {"INBOX": [], "Archive": [{"uid": "7", "flags": "()", "sha256": "abc"}]}
        ok, _ = m.evaluate_action("move", "Move to folder", PRE, post, True, True)
        self.assertTrue(ok)

    def test_flag_passes_when_seen_flagged_hash_same(self):
        post = {"INBOX": [{"uid": "1", "flags": r"\Flagged", "sha256": "abc"}],
                "Archive": []}
        ok, _ = m.evaluate_action("flag", "Flag the mail, don't process flagged mails",
                                  PRE, post, True, True)
        self.assertTrue(ok)

    def test_tag_passes_when_keyword_present(self):
        post = {"INBOX": [{"uid": "1", "flags": "synth89tag", "sha256": "abc"}],
                "Archive": []}
        ok, _ = m.evaluate_action("tag", "Tag the mail with specified tag",
                                  PRE, post, True, True,
                                  synthetic_keyword="synth89tag")
        self.assertTrue(ok)

    def test_parse_flags(self):
        self.assertEqual(m.parse_flags(r"1 (FLAGS (\Seen \Flagged) UID 1)"),
                         r"\Seen \Flagged")
        self.assertEqual(m.parse_flags(""), "")

    def test_mark_read_passes_when_seen(self):
        post = {"INBOX": [{"uid": "1", "flags": r"\Seen", "sha256": "abc"}],
                "Archive": []}
        ok, _ = m.evaluate_action("mark-read", "Mark as read", PRE, post, True, True)
        self.assertTrue(ok)

    def test_missing_doc_or_checksum_fails(self):
        ok, _ = m.evaluate_action("delete", "Delete", PRE, GONE, False, True)
        self.assertFalse(ok)
        ok, _ = m.evaluate_action("delete", "Delete", PRE, GONE, True, False)
        self.assertFalse(ok)


class TestCombine(unittest.TestCase):
    def test_combine_and_render(self):
        per = [{"action_requested": "delete", "action_label": "Delete",
                "action_code": 1, "action_field": "action", "rule_payload": {},
                "attach_sha256": "x", "doc_checksums": {}, "imap_pre": PRE,
                "imap_post": GONE, "verdict_pass": True, "teardown_exit": 0,
                "leftover_containers": [], "ports_free": {}, "checks": []}]
        combined = m.combine(per)
        self.assertEqual(combined["summary"]["delete"]["verdict_pass"], True)
        md = m.render_markdown(combined)
        self.assertIn("## delete: PASS", md)
        self.assertIn("PR #163", md)


if __name__ == "__main__":
    unittest.main()
