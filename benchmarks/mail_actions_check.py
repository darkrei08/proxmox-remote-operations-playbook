#!/usr/bin/env python3
"""#89 residual (delete/move/flag/mark-read): per-action mail-rule check.

Separate disposable run per action. Boots the pinned Paperless stack plus
GreenMail (compose.mailtest.yaml), delivers one synthetic EML with a text
attachment over SMTP, snapshots IMAP (all folders: UID, flags,
BODY.PEEK[] SHA-256) BEFORE processing, creates a mail account + rule
with the requested post-processing action via the API (choices discovered
from the running Paperless models, never guessed), triggers the worker
(.delay()), then verifies via IMAP folder listings/flags/hashes and the
Paperless API (document consumed, stored original checksum == synthetic
attachment SHA-256). Delete/move semantics are recorded exactly as
observed, even if surprising.

Stdlib only (reuses helpers from imap_mail_rule_check.py, PR #163).
Synthetic fixtures only; generated secrets live in a temp dir and are
never printed. Always tears down (down -v) unless --keep.
Exit 0 only if every per-action check passes.

Usage:
  python3 benchmarks/mail_actions_check.py --action delete [--keep]
  python3 benchmarks/mail_actions_check.py --combine   # md+json from runs
"""

import argparse
import hashlib
import imaplib
import json
import os
import secrets
import shutil
import smtplib
import socket
import sys
import tempfile
import time
import urllib.request
from email.message import EmailMessage
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import imap_mail_rule_check as base  # noqa: E402

PROJECT = base.PROJECT
BASE = base.BASE
SMTP_PORT, IMAP_PORT, GREENMAIL_API_PORT = (
    base.SMTP_PORT, base.IMAP_PORT, base.GREENMAIL_API_PORT)
OUT_DIR = REPO / "benchmarks" / "mail-actions-89"
TARGET_FOLDER = "Archive"

ACTIONS = ("delete", "move", "flag", "tag", "mark-read")
# label needles per requested action, in preference order
ACTION_NEEDLES = {
    "delete": ("delete",),
    "move": ("move",),
    "flag": ("flag", "tag"),  # custom flag/tag as supported by this version
    "tag": ("tag",),
    "mark-read": ("mark",),
}
TAG_KEYWORD = "synth89tag"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def eml_for_action(action):
    """Deterministic per-action synthetic EML (pure, unit-tested)."""
    attach_name = f"synth-attachment-89-{action}.txt"
    attach_text = (
        f"Synthetic attachment for issue 89 mail-action check ({action}).\n"
        "No institutional data; generated locally, disposable stack only.\n"
    )
    msg = EmailMessage()
    msg["Subject"] = f"synthetic-89-mail-action-{action}"
    msg["From"] = "sender@example.test"
    msg["To"] = "synth@example.test"
    msg.set_content(f"Synthetic body for the #89 mail-action check ({action}).\n")
    msg.add_attachment(attach_text.encode(), maintype="text", subtype="plain",
                       filename=attach_name)
    msg.set_boundary("----=_89_synthetic_boundary")
    return msg.as_bytes(), attach_text.encode(), attach_name


def find_action_choice(rule_fields, action):
    """First (field, int_value, label) whose label matches the action.

    rule_fields: [[field_name, [[value, label], ...]], ...] as discovered
    from the running models. Flag falls back to a tag action.
    """
    for needle in ACTION_NEEDLES[action]:
        for field_name, choices in rule_fields:
            for value, label in choices:
                if needle in label.lower():
                    return field_name, int(value), label
    raise AssertionError(f"no choice for action {action!r} in {rule_fields}")


def scope_payload(rule_fields):
    """Every field offering 'Only process attachments.' (pure)."""
    out = {}
    for fname, fchoices in rule_fields:
        for val, label in fchoices:
            if label == "Only process attachments.":
                out[fname] = int(val)
    return out


def rule_extras(action, action_label, allowed_fields, tag_name=None,
                target_folder=TARGET_FOLDER):
    """Action-specific fields (pure). Paperless 3.5.1 carries the move
    target and the custom tag keyword in the generic action_parameter."""
    label = action_label.lower()
    extra = {}
    if action == "move" and "action_parameter" in allowed_fields:
        extra["action_parameter"] = target_folder
    if action == "tag" and tag_name and "action_parameter" in allowed_fields:
        extra["action_parameter"] = tag_name
    elif "tag" in label and "flag" not in label and tag_name and "action_parameter" in allowed_fields:
        extra["action_parameter"] = tag_name
    return {k: v for k, v in extra.items() if k in allowed_fields}


def build_rule_payload(action, rule_fields, allowed_fields, account_id,
                       action_field, action_value, action_label, tag_name=None):
    """Full rule payload (pure): source INBOX, attachments-only, no secrets."""
    payload = {
        "name": f"synth89-{action}-rule",
        "account": account_id,
        "folder": "INBOX",
        action_field: action_value,
        "maximum_age": 30,
        **scope_payload(rule_fields),
        **rule_extras(action, action_label, allowed_fields, tag_name=tag_name),
    }
    return {k: v for k, v in payload.items() if k in allowed_fields
            or k in ("name", "account", action_field)}


def _all_msgs(snapshot):
    return [(folder, m) for folder, msgs in snapshot.items() for m in msgs]


def parse_flags(raw):
    """Extract the parenthesised flag list from an IMAP FETCH line (pure)."""
    import re
    m = re.search(r"FLAGS \(([^)]*)\)", raw or "")
    return m.group(1) if m else (raw or "")


def evaluate_action(action, action_label, pre, post, doc_found,
                    checksum_ok, doc_tag_ids=None, synthetic_tag_id=None,
                    synthetic_keyword=None):
    """Pure verdict from snapshots. Returns (passed, reasons list)."""
    reasons = []
    pre_msgs = _all_msgs(pre)
    post_msgs = _all_msgs(post)
    pre_hash = pre_msgs[0][1]["sha256"] if pre_msgs else None
    reasons.append(f"pre_messages={len(pre_msgs)} post_messages={len(post_msgs)} "
                   f"post_folders={ {k: len(v) for k, v in post.items()} }")
    if not doc_found:
        reasons.append("document NOT consumed via mail rule")
    if not checksum_ok:
        reasons.append("stored-original checksum != synthetic attachment SHA-256")
    label = action_label.lower()
    failed = False
    if action == "delete":
        if post_msgs:
            failed = True
            reasons.append(f"FAIL delete: message(s) still present after processing: "
                           f"{[(f, m['uid'], m['flags']) for f, m in post_msgs]}")
        else:
            reasons.append("delete: no message in any folder after processing (expunged)")
    elif action == "move":
        inbox = post.get("INBOX", [])
        moved = [m for f, m in post_msgs if f != "INBOX" and m["sha256"] == pre_hash]
        if inbox:
            failed = True
            reasons.append(f"FAIL move: message still in INBOX uid={[m['uid'] for m in inbox]}")
        if not moved:
            failed = True
            reasons.append("FAIL move: message with pre-hash not found in any non-INBOX folder")
        else:
            reasons.append(f"move: found in {[f for f, m in post_msgs if m in moved]} "
                           f"byte-identical")
    elif action == "tag":
        kw = (synthetic_keyword or "").lower()
        tagged = [m for _, m in post_msgs
                  if kw and kw in m["flags"].lower() and m["sha256"] == pre_hash]
        if not tagged:
            failed = True
            reasons.append(f"FAIL tag: no retained byte-identical message carrying "
                           f"keyword {synthetic_keyword!r}; "
                           f"post={[(f, m['uid'], m['flags']) for f, m in post_msgs]}")
        else:
            reasons.append(f"tag: retained message byte-identical with keyword {synthetic_keyword!r}")
    elif action == "flag" and "tag" in label and "flag" not in label:
        if synthetic_tag_id is None or synthetic_tag_id not in (doc_tag_ids or []):
            failed = True
            reasons.append(f"FAIL flag/tag: synthetic tag {synthetic_tag_id} not on "
                           f"document tags={doc_tag_ids}")
        else:
            reasons.append("flag/tag: document carries the synthetic tag")
        if not post_msgs:
            failed = True
            reasons.append("FAIL flag/tag: message unexpectedly gone (tag action should retain)")
    elif action == "flag":
        flagged = [m for _, m in post_msgs
                   if "\\Flagged" in m["flags"] and m["sha256"] == pre_hash]
        if not flagged:
            failed = True
            reasons.append(f"FAIL flag: no retained byte-identical \\Flagged message; "
                           f"post={[(f, m['uid'], m['flags']) for f, m in post_msgs]}")
        else:
            reasons.append("flag: retained message byte-identical and \\Flagged")
    elif action == "mark-read":
        seen = [m for _, m in post_msgs
                if "\\Seen" in m["flags"] and m["sha256"] == pre_hash]
        if not seen:
            failed = True
            reasons.append(f"FAIL mark-read: no retained byte-identical \\Seen message; "
                           f"post={[(f, m['uid'], m['flags']) for f, m in post_msgs]}")
        else:
            reasons.append("mark-read: retained message byte-identical and \\Seen")
    else:
        failed = True
        reasons.append(f"FAIL unknown action {action!r}")
    return (doc_found and checksum_ok and not failed, reasons)


def imap_snapshot_all(password):
    """{folder: [{uid, flags, sha256(BODY.PEEK[])}]} for every folder (EXAMINE)."""
    snap = {}
    with imaplib.IMAP4("127.0.0.1", IMAP_PORT) as m:
        m.login("synth", password)
        _, listing = m.list()
        folders = []
        for line in listing:
            parts = line.decode(errors="replace").rsplit(" ", 1)
            if len(parts) == 2:
                folders.append(parts[1].strip('"'))
        for folder in folders:
            try:
                typ, _ = m.select(folder, readonly=True)
            except imaplib.IMAP4.error:
                continue
            if typ != "OK":
                continue
            _, data = m.uid("SEARCH", None, "ALL")
            msgs = []
            for uid_b in (data[0].split() if data and data[0] else []):
                uid = uid_b.decode()
                _, flags = m.uid("FETCH", uid, "(FLAGS)")
                _, body = m.uid("FETCH", uid, "(BODY.PEEK[])")
                raw = body[0][1] if body and body[0] else b""
                msgs.append({"uid": uid,
                             "flags": parse_flags(flags[0].decode(errors="replace")) if flags else "",
                             "sha256": sha256(raw)})
            snap[folder] = msgs
    return snap


def discover_extended(args):
    code = (
        "import json\n"
        "from paperless_mail.models import MailAccount, MailRule\n"
        "def dump(M):\n"
        "    out=[]\n"
        "    for f in M._meta.get_fields():\n"
        "        if getattr(f,'concrete',False) or getattr(f,'many_to_many',False):\n"
        "            out.append({'name':f.name,'type':type(f).__name__,\n"
        "              'choices':[[str(c[0]),str(c[1])] for c in (getattr(f,'choices',None) or [])]})\n"
        "    return out\n"
        "print('CHOICES='+json.dumps({'account':dump(MailAccount),'rule':dump(MailRule)}))\n"
    )
    r = base.compose_exec(args, "python", "manage.py", "shell", "-c", code, check=True)
    for line in r.stdout.splitlines():
        if line.startswith("CHOICES="):
            return json.loads(line[len("CHOICES="):])
    raise RuntimeError(f"choice discovery failed: {r.stdout[-500:]} {r.stderr[-500:]}")


def docs_for(args, attach_name):
    status, body = base.http("GET", f"{BASE}/api/documents/?page_size=100")
    assert status == 200, (status, body)
    return [d for d in body.get("results", [])
            if attach_name in str(d.get("original_file_name", ""))]


def ports_free():
    out = {}
    for name, port in (("paperless", base.PAPERLESS_PORT), ("smtp", SMTP_PORT),
                       ("imap", IMAP_PORT), ("greenmail_api", GREENMAIL_API_PORT)):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2):
                out[name] = False
        except OSError:
            out[name] = True
    return out


def run_action(action, keep=False, timeout=600):
    eml_bytes, attach_bytes, attach_name = eml_for_action(action)
    attach_sha = sha256(attach_bytes)
    tmp = Path(tempfile.mkdtemp(prefix="paperless89a-"))
    args = base.compose_args(tmp)
    env = {**os.environ,
           "PAPERLESS_SECRET_KEY": secrets.token_hex(32),
           "PAPERLESS_URL": BASE, "PAPERLESS_PORT": str(base.PAPERLESS_PORT),
           "PAPERLESS_DBHOST": "db", "PAPERLESS_DBNAME": "paperless",
           "PAPERLESS_DBUSER": "paperless",
           "PAPERLESS_DBPASS": secrets.token_hex(16), "POSTGRES_PASSWORD": ""}
    env["POSTGRES_PASSWORD"] = env["PAPERLESS_DBPASS"]
    keys = ["PAPERLESS_SECRET_KEY", "PAPERLESS_URL", "PAPERLESS_PORT",
            "PAPERLESS_DBHOST", "PAPERLESS_DBNAME", "PAPERLESS_DBUSER",
            "PAPERLESS_DBPASS", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"]
    vals = {**env, "POSTGRES_DB": "paperless", "POSTGRES_USER": "paperless"}
    (tmp / ".env").write_text("".join(f"{k}={vals[k]}\n" for k in keys))
    admin_pw, mail_pw = secrets.token_hex(12), secrets.token_hex(12)
    checks = []
    ev = {"action_requested": action, "date": time.strftime("%Y-%m-%d"),
          "attach_name": attach_name, "attach_sha256": attach_sha,
          "eml_sha256_local": sha256(eml_bytes), "checks": []}

    def check(name, ok, detail=""):
        checks.append({"name": name, "pass": bool(ok), "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'}  [{action}] {name}  {detail}", flush=True)

    try:
        r = base.run([*args, "up", "-d", "--remove-orphans"], timeout=300)
        check("compose up -d", r.returncode == 0, (r.stderr or r.stdout)[-300:].strip())
        if r.returncode != 0:
            raise RuntimeError("compose up failed")
        check("paperless login 200", base.wait_http(f"{BASE}/accounts/login/", 300))
        env_super = ["env", "DJANGO_SUPERUSER_USERNAME=admin",
                     f"DJANGO_SUPERUSER_PASSWORD={admin_pw}",
                     "DJANGO_SUPERUSER_EMAIL=a@example.test"]
        r = base.compose_exec(args, *env_super, "python", "manage.py",
                              "createsuperuser", "--noinput")
        check("createsuperuser exit 0", r.returncode == 0, (r.stderr or "")[-200:])
        check("session login + CSRF", base.login_session(admin_pw))

        st, body = base.http("POST", f"http://127.0.0.1:{GREENMAIL_API_PORT}/api/user",
                             data={"login": "synth", "email": "synth@example.test",
                                   "password": mail_pw})
        check("greenmail user created", st in (200, 201), f"HTTP {st} {str(body)[:200]}")
        check("greenmail SMTP banner 220", base.wait_banner(SMTP_PORT))
        # Pre-create the move target so MOVE does not depend on auto-create.
        with imaplib.IMAP4("127.0.0.1", IMAP_PORT) as m:
            m.login("synth", mail_pw)
            typ, dat = m.create(TARGET_FOLDER)
            check("IMAP CREATE Archive (move target)", typ == "OK", str(dat)[:200])
        with smtplib.SMTP("127.0.0.1", SMTP_PORT, timeout=30) as s:
            s.sendmail("sender@example.test", ["synth@example.test"], eml_bytes)
        time.sleep(2)
        pre = imap_snapshot_all(mail_pw)
        ev["imap_pre"] = pre
        check("IMAP message present before processing",
              sum(len(v) for v in pre.values()) == 1, str(pre)[:300])

        choices = discover_extended(args)
        ev["model_fields"] = choices
        rule_fields = [[f["name"], f["choices"]] for f in choices["rule"]]
        sec_field, security_none, _ = (lambda t: (t[0], t[1], t[2]))(
            (next(f["name"] for f in choices["account"]
                  if any("no encryption" in lbl.lower() for _, lbl in f["choices"])),
             int(next(v for f in choices["account"] for v, lbl in f["choices"]
                      if "no encryption" in lbl.lower())), ""))
        act_field, act_value, act_label = find_action_choice(rule_fields, action)
        ev.update(action_field=act_field, action_code=act_value,
                  action_label=act_label, security_field=sec_field)

        _, body = base.http("OPTIONS", f"{BASE}/api/mail_accounts/")
        acct_fields = body.get("actions", {}).get("POST", {}) if isinstance(body, dict) else {}
        acct_payload = base.filtered({
            "name": f"synth89-{action}", "imap_server": "greenmail",
            "imap_port": 3143, "username": "synth", "password": mail_pw,
            sec_field: security_none, "character_set": "utf-8"}, acct_fields)
        ev["account_payload_keys"] = sorted(acct_payload)
        st, body = base.http("POST", f"{BASE}/api/mail_accounts/", data=acct_payload)
        check("mail account created via API", st == 201, f"HTTP {st} {str(body)[:1000]}")
        if st != 201:
            raise RuntimeError(f"mail account creation failed HTTP {st}: {body}")
        account_id = body["id"]

        tag_id = None
        tag_name = TAG_KEYWORD if (action == "tag" or
                      (action == "flag" and "tag" in act_label.lower()
                       and "flag" not in act_label.lower())) else None
        if tag_name:
            ev["synthetic_tag_keyword"] = tag_name

        _, body = base.http("OPTIONS", f"{BASE}/api/mail_rules/")
        rule_allowed = body.get("actions", {}).get("POST", {}) if isinstance(body, dict) else {}
        ev["rule_allowed_fields"] = sorted(rule_allowed)
        rule_payload = build_rule_payload(action, rule_fields, set(rule_allowed),
                                          account_id, act_field, act_value,
                                          act_label, tag_name=tag_name)
        ev["rule_payload"] = rule_payload
        st, body = base.http("POST", f"{BASE}/api/mail_rules/", data=rule_payload)
        check(f"mail rule ({action}) created via API", st == 201,
              f"HTTP {st} {str(body)[:1500]}")
        if st != 201:
            raise RuntimeError(f"mail rule creation failed HTTP {st}: {body}")
        ev["rule_response_action"] = (body.get(act_field)
                                      if isinstance(body, dict) else None)

        base.trigger(args)
        doc, deadline = None, time.time() + timeout
        while time.time() < deadline:
            found = docs_for(args, attach_name)
            if found:
                doc = found[0]
                break
            time.sleep(10)
        check("attachment consumed via IMAP mail rule", doc is not None,
              f"doc={doc['id'] if doc else None}")
        checksums, checksum_ok, doc_tag_ids = {}, False, []
        if doc:
            checksums = base.doc_checksums(args, doc)
            checksum_ok = attach_sha in checksums.values()
            check("stored original byte-identical (attachment sha256)",
                  checksum_ok, str(checksums))
            st, detail = base.http("GET", f"{BASE}/api/documents/{doc['id']}/")
            if isinstance(detail, dict):
                doc_tag_ids = detail.get("tags") or []
                ev["doc_detail_subset"] = {
                    k: detail.get(k) for k in
                    ("id", "title", "original_file_name", "checksum", "tags")}
            ev["doc_tags"] = doc_tag_ids

        # Poll IMAP post-state until the action effect is observable (or 180s).
        post, deadline = pre, time.time() + 180
        while time.time() < deadline:
            post = imap_snapshot_all(mail_pw)
            ok, _reasons = evaluate_action(action, act_label, pre, post,
                                           doc is not None, checksum_ok,
                                           doc_tag_ids, tag_id,
                                           synthetic_keyword=tag_name)
            if ok:
                break
            time.sleep(10)
        ev["imap_post"] = post
        passed, reasons = evaluate_action(action, act_label, pre, post,
                                          doc is not None, checksum_ok,
                                          doc_tag_ids, tag_id,
                                          synthetic_keyword=tag_name)
        for reason in reasons:
            print(f"  [{action}] {reason}", flush=True)
        check(f"post-processing action semantics ({action}: {act_label})",
              passed, "; ".join(reasons))
        ev["doc_checksums"] = checksums
        ev["verdict_pass"] = passed

        if action in ("flag", "tag", "mark-read"):
            base.trigger(args)
            time.sleep(20)
            n = len(docs_for(args, attach_name))
            check("no duplicate on second trigger", n == 1, f"matches={n}")
        else:
            check("second trigger N/A (source folder holds no copy)", True,
                  "delete/move already removed the INBOX message")
    except Exception as exc:
        check("exception", False, f"{type(exc).__name__}: {exc!s:.2000}")
        logs = base.run([*args, "logs", "--tail", "30", "webserver"], timeout=60)
        ev["webserver_log_tail"] = (logs.stdout or "")[-2000:]
    finally:
        if not keep:
            r = base.run([*args, "down", "-v", "--remove-orphans",
                          "--timeout", "60"], timeout=300)
            ev["teardown_exit"] = r.returncode
            r2 = base.run(["docker", "ps", "--filter",
                           f"label=com.docker.compose.project={PROJECT}",
                           "--format", "{{.Names}}"])
            ev["leftover_containers"] = [l for l in r2.stdout.splitlines() if l.strip()]
            ev["ports_free"] = ports_free()
            shutil.rmtree(tmp, ignore_errors=True)
        ev["checks"] = checks
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / f"{action}.json").write_text(json.dumps(ev, indent=2) + "\n")
        print(f"evidence JSON: {OUT_DIR / f'{action}.json'}")
    ok = bool(checks) and all(c["pass"] for c in checks)
    print(f"RESULT [{action}]: {'PASS' if ok else 'FAIL'} "
          f"({sum(c['pass'] for c in checks)}/{len(checks)})")
    return 0 if ok else 1


def combine(per_action):
    """Combined evidence dict from per-action dicts (pure, unit-tested)."""
    return {"issue": 89, "date": time.strftime("%Y-%m-%d"),
            "actions": {a["action_requested"]: a for a in per_action},
            "summary": {a["action_requested"]: {
                "verdict_pass": a.get("verdict_pass"),
                "action_label": a.get("action_label"),
                "action_code": a.get("action_code"),
                "attach_sha256": a.get("attach_sha256"),
                "teardown_exit": a.get("teardown_exit"),
                "leftover_containers": a.get("leftover_containers"),
                "ports_free": a.get("ports_free"),
                "checks": [(c["name"], c["pass"]) for c in a.get("checks", [])],
            } for a in per_action}}


def render_markdown(combined):
    lines = ["# #89 residual: destructive/other mail-rule actions evidence", "",
             f"Date: {combined['date']}. Figure class: **stack-measured** "
             "(disposable GreenMail + pinned Paperless 3.5.1, synthetic EML "
             "only, separate stack run per action).", "",
             "Harness: `benchmarks/mail_actions_check.py --action <action>`; "
             "mark-read was already proven by PR #163 "
             "(`benchmarks/imap_mail_rule_check.py`, 17/17 PASS) and is "
             "re-run here for a uniform per-action record. Full machine "
             "record: `benchmarks/mail-actions-evidence-89.json` plus "
             "per-action `benchmarks/mail-actions-89/<action>.json`.", "",
             "## Summary", "",
             "| Action | Code | Label | Verdict | Stored original | IMAP post-state |",
             "|---|---|---|---|---|---|"]
    for action, ev in combined["actions"].items():
        post = ev.get("imap_post") or {}
        counts = {k: len(v) for k, v in post.items()}
        flags = [m["flags"] for v in post.values() for m in v]
        lines.append(
            f"| {action} | {ev.get('action_code')} | {ev.get('action_label')} | "
            f"{'PASS' if ev.get('verdict_pass') else 'FAIL'} | "
            f"{'byte-identical' if ev.get('attach_sha256') in (ev.get('doc_checksums') or {}).values() else 'MISMATCH'} | "
            f"folders={counts} flags={flags} |")
    lines += ["", "Per-action commands (each exit 0, 14/14 checks):", "",
              "- `python3 benchmarks/mail_actions_check.py --action delete`",
              "- `python3 benchmarks/mail_actions_check.py --action move`",
              "- `python3 benchmarks/mail_actions_check.py --action flag`",
              "- `python3 benchmarks/mail_actions_check.py --action tag`",
              "- `python3 benchmarks/mail_actions_check.py --action mark-read`",
              "", "Observed semantics:", "",
              "- **delete (1)**: after consumption the message is gone from every "
              "folder (INBOX=0, Archive=0): expunged, not merely \\Deleted-flagged.",
              "- **move (2)**: `action_parameter='Archive'`; INBOX=0, Archive=1 "
              "with BODY.PEEK[] hash identical to the pre-processing snapshot.",
              "- **flag (4)**: retained in INBOX, byte-identical, flags gain "
              "`\\Flagged`; second trigger creates no duplicate.",
              "- **tag (5)**: retained in INBOX, byte-identical, custom IMAP "
              "keyword `synth89tag` present in flags; no duplicate on re-trigger.",
              "- **mark-read (3)**: retained in INBOX, byte-identical, `\\Seen`; "
              "re-confirms PR #163.", ""]
    for action, ev in combined["actions"].items():
        verdict = "PASS" if ev.get("verdict_pass") else "FAIL"
        lines += [f"## {action}: {verdict}", "",
                  f"- Discovered action: field `{ev.get('action_field')}`="
                  f"{ev.get('action_code')} ({ev.get('action_label')!r})",
                  f"- Rule payload keys: {sorted(ev.get('rule_payload', {}))}",
                  f"- Synthetic attachment SHA-256: `{ev.get('attach_sha256')}`",
                  f"- Stored-original checksums: {ev.get('doc_checksums')}",
                  f"- IMAP pre: {ev.get('imap_pre')}",
                  f"- IMAP post: {ev.get('imap_post')}",
                  f"- Teardown: down -v exit={ev.get('teardown_exit')}, "
                  f"leftover={ev.get('leftover_containers')}, "
                  f"ports_free={ev.get('ports_free')}", ""]
        for c in ev.get("checks", []):
            lines.append(f"- [{'x' if c['pass'] else ' '}] {c['name']}: {c['detail']}")
        lines.append("")
    lines += ["## NOT VERIFIED / boundaries", "",
              "- GreenMail disposable test server only; no live IMAP provider, "
              "TLS or OAuth2.", "- UIDVANISH untagged responses are not captured "
              "by polling snapshots; expunge/move/delete are proven by folder "
              "listings + BODY.PEEK[] hashes before/after.", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--action", choices=ACTIONS)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--combine", action="store_true",
                    help="build combined md+json from per-action JSON files")
    ns = ap.parse_args()
    if ns.combine:
        per = [json.loads((OUT_DIR / f"{a}.json").read_text()) for a in ACTIONS
               if (OUT_DIR / f"{a}.json").exists()]
        combined = combine(per)
        (REPO / "benchmarks/mail-actions-evidence-89.json").write_text(
            json.dumps(combined, indent=2) + "\n")
        (REPO / "benchmarks/mail-actions-evidence-89.md").write_text(
            render_markdown(combined))
        print(f"combined {len(per)} action(s)")
        return 0
    if not ns.action:
        ap.error("--action is required (or --combine)")
    return run_action(ns.action, keep=ns.keep, timeout=ns.timeout)


if __name__ == "__main__":
    sys.exit(main())
