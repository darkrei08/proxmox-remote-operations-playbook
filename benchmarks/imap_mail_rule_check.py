#!/usr/bin/env python3
"""#89 residual: mail-rule ingestion via a disposable local IMAP server.

Boots the pinned Paperless stack plus GreenMail (compose.mailtest.yaml),
delivers one synthetic EML with a text attachment over SMTP, proves the
IMAP message exists with a known hash BEFORE processing, creates a mail
account + attachments-only rule with the non-destructive `mark_read`
post-processing action via the API, triggers the worker path (.delay()),
then proves: (1) the attachment was consumed byte-identically (hash
agreement), (2) the original message is still in INBOX, byte-identical,
now marked read, (3) a second trigger does not duplicate the document
(UID processed-mail tracking while retained). Also re-checks the scanned
PNG (it/clean) content-length delta left unexplained by PR #121.

Stdlib only. Synthetic fixtures only; generated secrets live in a temp
dir and are never printed. The stack is always torn down (down -v)
unless --keep is passed. Exit 0 only if every check passes.

Usage:
  python3 benchmarks/imap_mail_rule_check.py [--keep] [--timeout 600]
"""

import argparse
import difflib
import hashlib
import http.cookiejar
import imaplib
import json
import os
import secrets
import socket
import smtplib
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from email.message import EmailMessage
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STACK = REPO / "stacks" / "paperless"
PROJECT = "paperless-mailtest89"
PAPERLESS_PORT = 18089
SMTP_PORT, IMAP_PORT, GREENMAIL_API_PORT = 11025, 11143, 18180
BASE = f"http://localhost:{PAPERLESS_PORT}"
ATTACH_NAME = "synth-attachment-89.txt"
ATTACH_TEXT = (
    "Synthetic attachment for issue 89 residual IMAP mail-rule check.\n"
    "No institutional data; generated locally, disposable stack only.\n"
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_eml() -> tuple[bytes, bytes]:
    """Deterministic synthetic EML + attachment bytes (pure, unit-tested)."""
    msg = EmailMessage()
    msg["Subject"] = "synthetic-89-imap-rule-check"
    msg["From"] = "sender@example.test"
    msg["To"] = "synth@example.test"
    msg.set_content("Synthetic body for the #89 mail-rule check.\n")
    msg.add_attachment(
        ATTACH_TEXT.encode(), maintype="text", subtype="plain", filename=ATTACH_NAME
    )
    msg.set_boundary("----=_89_synthetic_boundary")  # deterministic bytes
    return msg.as_bytes(), ATTACH_TEXT.encode()


def content_delta(reported: str, expected: str) -> dict:
    """Classify a raw-vs-expected content difference (pure, unit-tested)."""
    ws = lambda s: " ".join(s.split())  # noqa: E731
    return {
        "raw_len": len(reported),
        "expected_len": len(expected),
        "delta": len(reported) - len(expected),
        "whitespace_normalized_equal": ws(reported) == ws(expected),
        "raw_equal": reported == expected,
    }


def run(cmd, *, timeout=120, capture=True, env=None, check=False):
    r = subprocess.run(cmd, capture_output=capture, text=True, timeout=timeout, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}): {cmd[0]} ...\n{r.stderr[-2000:]}")
    return r


_jar = http.cookiejar.CookieJar()
_opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_jar))


def _csrf_token():
    for c in _jar:
        if c.name == "csrftoken":
            return c.value
    return ""


def http(method, url, *, data=None, timeout=30):
    """Session-authenticated request (Paperless 3.5.1: token POSTs hit CSRF)."""
    req = urllib.request.Request(url, method=method)
    if method not in ("GET", "HEAD", "OPTIONS") and _csrf_token():
        req.add_header("X-CSRFToken", _csrf_token())
    body = None
    if data is not None:
        if isinstance(data, (bytes, bytearray)):
            body = bytes(data)
        else:
            body = json.dumps(data).encode()
            req.add_header("Content-Type", "application/json")
    try:
        with _opener.open(req, data=body, timeout=timeout) as resp:
            raw = resp.read().decode(errors="replace")
            return resp.status, (json.loads(raw) if raw.strip().startswith(("{", "[")) else raw)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:2000]


def login_session(password):
    """Django login (form field is `login`, not `username`, in 3.5.1)."""
    http("GET", f"{BASE}/accounts/login/")
    form = urllib.parse.urlencode({
        "login": "admin", "password": password,
        "csrfmiddlewaretoken": _csrf_token(), "next": "/",
    }).encode()
    req = urllib.request.Request(f"{BASE}/accounts/login/", data=form, method="POST")
    req.add_header("Referer", f"{BASE}/accounts/login/")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with _opener.open(req, timeout=30) as resp:
        status = resp.status
    st, _body = http("GET", f"{BASE}/api/documents/?page_size=1")
    return status == 200 and st == 200


def compose_args(tmp: Path):
    return [
        "docker", "compose", "-p", PROJECT,
        "--env-file", str(tmp / ".env"),
        "-f", str(STACK / "compose.yaml"),
        "-f", str(STACK / "compose.profile-a.yaml"),
        "-f", str(STACK / "compose.mailtest.yaml"),
    ]


def compose_exec(args, *inner, timeout=180, check=False):
    return run([*args, "exec", "-T", "webserver", *inner], timeout=timeout, check=check)


def wait_http(url, deadline_s, needle_status=200):
    end = time.time() + deadline_s
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                if r.status == needle_status:
                    return True
        except Exception:
            pass
        time.sleep(5)
    return False


def wait_banner(port, prefix=b"220", deadline_s=180):
    end = time.time() + deadline_s
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
                if s.recv(1024).startswith(prefix):
                    return True
        except OSError:
            pass
        time.sleep(3)
    return False


def imap_snapshot(password):
    """Return (uid, flags, sha256 of raw BODY.PEEK[]) for the sole INBOX msg."""
    with imaplib.IMAP4("127.0.0.1", IMAP_PORT) as m:
        m.login("synth", password)  # GreenMail user id is the login, not the email
        m.select("INBOX")
        _, data = m.uid("SEARCH", None, "ALL")
        uids = data[0].split()
        if len(uids) != 1:
            raise AssertionError(f"expected 1 INBOX message, got {len(uids)}")
        uid = uids[0].decode()
        _, flags = m.uid("FETCH", uid, "(FLAGS)")
        _, body = m.uid("FETCH", uid, "(BODY.PEEK[])")
        raw = body[0][1] if body and body[0] else b""
        return uid, flags[0].decode(errors="replace"), sha256(raw)


def discover_choices(args):
    code = (
        "import json\n"
        "from paperless_mail.models import MailAccount, MailRule\n"
        "def dump(M):\n"
        "    return [[f.name, [[str(c[0]), str(c[1])] for c in (f.choices or [])]]"
        " for f in M._meta.get_fields() if getattr(f, 'concrete', False)]\n"
        "print('CHOICES=' + json.dumps({'account': dump(MailAccount), 'rule': dump(MailRule)}))\n"
    )
    r = compose_exec(args, "python", "manage.py", "shell", "-c", code, check=True)
    for line in r.stdout.splitlines():
        if line.startswith("CHOICES="):
            return json.loads(line[len("CHOICES="):])
    raise RuntimeError(f"choice discovery failed: {r.stdout[-500:]} {r.stderr[-500:]}")


def find_choice(fields, *needles):
    """Return (field_name, int_code) for the first choice label matching."""
    for field_name, choices in fields:
        for value, label in choices:
            if any(n in label.lower() for n in needles):
                return field_name, int(value)
    raise AssertionError(f"no choice matching {needles} in {fields}")


def options_post(url):
    status, body = http("OPTIONS", url)
    try:
        return body["actions"]["POST"]
    except Exception:
        raise AssertionError(f"OPTIONS {url} -> {status}: {str(body)[:800]}")


def filtered(payload, allowed):
    return {k: v for k, v in payload.items() if k in allowed}


def trigger(args):
    code = (
        "import paperless_mail.tasks as mt;"
        "from paperless.celery import app;"
        "names=[k for k in app.tasks if 'mail' in k.lower()];"
        "print('TASKS='+repr(names));"
        "mt.process_mail_accounts.delay(); print('TRIGGERED')"
    )
    r = compose_exec(args, "python", "manage.py", "shell", "-c", code, check=True, timeout=120)
    assert "TRIGGERED" in r.stdout, r.stdout[-1000:]
    return [l for l in r.stdout.splitlines() if l.startswith("TASKS=")]


def docs_with_attachment():
    status, body = http("GET", f"{BASE}/api/documents/?page_size=100")
    assert status == 200, (status, body)
    return [d for d in body.get("results", []) if ATTACH_NAME in str(d.get("original_file_name", ""))]


def doc_checksums(args, doc):
    status, body = http("GET", f"{BASE}/api/documents/{doc['id']}/")
    cands = {}
    if isinstance(body, dict):
        if body.get("checksum"):
            cands["api_checksum"] = body["checksum"]
        for v in body.get("versions") or []:
            if isinstance(v, dict) and v.get("checksum"):
                cands["api_versions_checksum"] = v["checksum"]
        name = body.get("original_file_name") or ""
        if name:
            r = run([*args, "exec", "-T", "webserver", "sha256sum",
                     f"/usr/src/paperless/media/documents/{name}"])
            if r.returncode == 0 and r.stdout.split():
                cands["in_container_original_sha256sum"] = r.stdout.split()[0]
    return cands


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--timeout", type=int, default=600)
    ns = ap.parse_args()

    checks: list[tuple[str, bool, str]] = []

    def check(name, ok, detail=""):
        checks.append((name, bool(ok), detail))
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}", flush=True)

    eml_bytes, attach_bytes = build_eml()
    attach_sha, eml_sha = sha256(attach_bytes), sha256(eml_bytes)
    tmp = Path(tempfile.mkdtemp(prefix="paperless89-"))
    args = compose_args(tmp)
    env = {
        **os.environ,
        "PAPERLESS_SECRET_KEY": secrets.token_hex(32),
        "PAPERLESS_URL": BASE,
        "PAPERLESS_PORT": str(PAPERLESS_PORT),
        "PAPERLESS_DBHOST": "db",
        "PAPERLESS_DBNAME": "paperless",
        "PAPERLESS_DBUSER": "paperless",
        "PAPERLESS_DBPASS": secrets.token_hex(16),
        "POSTGRES_PASSWORD": "",  # filled below, must equal PAPERLESS_DBPASS
    }
    env["POSTGRES_PASSWORD"] = env["PAPERLESS_DBPASS"]
    # .env contains exactly the compose vars (temp dir, never committed):
    keys = ["PAPERLESS_SECRET_KEY", "PAPERLESS_URL", "PAPERLESS_PORT", "PAPERLESS_DBHOST",
            "PAPERLESS_DBNAME", "PAPERLESS_DBUSER", "PAPERLESS_DBPASS",
            "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"]
    vals = {**env, "POSTGRES_DB": "paperless", "POSTGRES_USER": "paperless"}
    (tmp / ".env").write_text("".join(f"{k}={vals[k]}\n" for k in keys))

    admin_pw = secrets.token_hex(12)
    mail_pw = secrets.token_hex(12)
    evidence = {"date": time.strftime("%Y-%m-%d"), "attach_sha256": attach_sha,
                "eml_sha256": eml_sha, "checks": []}
    try:
        r = run([*args, "up", "-d", "--remove-orphans"], timeout=300)
        check("compose up -d", r.returncode == 0, (r.stderr or r.stdout)[-300:].strip())
        if r.returncode != 0:
            raise RuntimeError("compose up failed")
        check("paperless login 200", wait_http(f"{BASE}/accounts/login/", 300))

        env_super = ["env", f"DJANGO_SUPERUSER_USERNAME=admin",
                     f"DJANGO_SUPERUSER_PASSWORD={admin_pw}", "DJANGO_SUPERUSER_EMAIL=a@example.test"]
        r = compose_exec(args, *env_super, "python", "manage.py", "createsuperuser", "--noinput")
        check("createsuperuser exit 0", r.returncode == 0, (r.stderr or "")[-200:])

        check("session login (admin) + CSRF", login_session(admin_pw))

        # GreenMail user + SMTP delivery + IMAP pre-processing snapshot.
        st, body = http("POST", f"http://127.0.0.1:{GREENMAIL_API_PORT}/api/user",
                        data={"login": "synth", "email": "synth@example.test", "password": mail_pw})
        check("greenmail user created", st in (200, 201), f"HTTP {st} {str(body)[:200]}")
        check("greenmail SMTP banner 220", wait_banner(SMTP_PORT))
        with smtplib.SMTP("127.0.0.1", SMTP_PORT, timeout=30) as s:
            s.sendmail("sender@example.test", ["synth@example.test"], eml_bytes)
        time.sleep(2)
        uid_pre, flags_pre, hash_pre = imap_snapshot(mail_pw)
        evidence.update(uid=uid_pre, imap_pre_flags=flags_pre, imap_pre_sha256=hash_pre)
        check("IMAP message present before processing", True, f"uid={uid_pre} sha256={hash_pre[:12]}...")

        choices = discover_choices(args)
        evidence["model_fields_with_choices"] = choices
        sec_field, security_none = find_choice(choices["account"], "no encryption")
        act_field, action_mark_read = find_choice(choices["rule"], "mark")
        # Both attachment_type and consumption_scope carry an "Only process
        # attachments." choice (code 1, discovered above); set every field
        # offering it so the rule scope is unambiguous.
        scope_payload = {}
        for fname, fchoices in choices["rule"]:
            for val, label in fchoices:
                if label == "Only process attachments.":
                    scope_payload[fname] = int(val)
        evidence["scope_payload"] = scope_payload
        evidence["security_field"] = sec_field
        evidence["action_field"] = act_field
        evidence["scope_field"] = scope_payload
        evidence["rule_scope_code"] = scope_payload.get("consumption_scope")

        status, body = http("OPTIONS", f"{BASE}/api/mail_accounts/")
        acct_fields = body.get("actions", {}).get("POST", {}) if isinstance(body, dict) else {}
        acct_payload = filtered({
            "name": "synth89", "imap_server": "greenmail", "imap_port": 3143,
            "username": "synth", "password": mail_pw,
            sec_field: security_none, "character_set": "utf-8",
        }, acct_fields)
        evidence["account_payload_keys"] = sorted(acct_payload)
        st, body = http("POST", f"{BASE}/api/mail_accounts/", data=acct_payload)
        check("mail account created via API", st == 201, f"HTTP {st} {str(body)[:2000]}")
        if st != 201:
            raise RuntimeError(f"mail account creation failed HTTP {st}: {body}")
        account_id = body["id"]

        status, body = http("OPTIONS", f"{BASE}/api/mail_rules/")
        rule_fields = body.get("actions", {}).get("POST", {}) if isinstance(body, dict) else {}
        rule_payload = filtered({
            "name": "synth89-rule", "account": account_id, "folder": "INBOX",
            act_field: action_mark_read, "maximum_age": 30, **scope_payload,
        }, rule_fields)
        evidence["rule_payload_keys"] = sorted(rule_payload)
        st, body = http("POST", f"{BASE}/api/mail_rules/", data=rule_payload)
        check("mail rule (attachments-only, mark_read) created", st == 201, f"HTTP {st} {str(body)[:2000]}")
        if st != 201:
            raise RuntimeError(f"mail rule creation failed HTTP {st}: {body}")
        evidence["rule_action_code"] = action_mark_read

        task_lines = trigger(args)
        evidence["task_lines"] = task_lines
        docs, deadline = [], time.time() + ns.timeout
        while time.time() < deadline:
            docs = docs_with_attachment()
            if docs:
                break
            time.sleep(10)
        check("attachment consumed via IMAP mail rule", len(docs) == 1, f"matches={len(docs)}")
        if docs:
            cands = doc_checksums(args, docs[0])
            evidence["doc_checksums"] = cands
            check("stored original byte-identical (attachment sha256)",
                  attach_sha in cands.values(), str(cands))

        uid_post, flags_post, hash_post = imap_snapshot(mail_pw)
        evidence.update(imap_post_flags=flags_post, imap_post_sha256=hash_post)
        check("original retained on server after processing (same UID)",
              uid_post == uid_pre, f"uid {uid_pre} -> {uid_post}")
        check("retained message byte-identical (IMAP pre/post hash)",
              hash_post == hash_pre, f"{hash_pre[:12]}... == {hash_post[:12]}...")
        check("mark_read applied (\\Seen flag)", "\\Seen" in flags_post, flags_post)

        trigger(args)
        time.sleep(20)
        docs2 = docs_with_attachment()
        check("no duplicate on second trigger (UID tracking)",
              len(docs2) == 1, f"matches={len(docs2)}")

        # Scanned PNG (it/clean) content-length delta from PR #121.
        manifest = json.loads((REPO / "benchmarks/corpus/scanned.manifest.json").read_text())
        entry = next(d for d in manifest["documents"]
                     if d["format"] == "png" and d["language"] == "it" and d["variant"] == "clean")
        png = REPO / "benchmarks/corpus/scanned" / entry["path"]
        boundary = "----89" + uuid.uuid4().hex
        post_body = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; "
            f"filename=\"{entry['path']}\"\r\nContent-Type: image/png\r\n\r\n"
        ).encode() + png.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(f"{BASE}/api/documents/post_document/", method="POST")
        req.add_header("X-CSRFToken", _csrf_token())
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        try:
            with _opener.open(req, data=post_body, timeout=120) as resp:
                png_status = resp.status
        except urllib.error.HTTPError as e:
            png_status = e.code
        check("scanned PNG upload HTTP 200", png_status == 200, f"HTTP {png_status}")
        png_doc, delta = None, None
        stem = entry["path"].rsplit(".", 1)[0]
        for _ in range(24):  # OCR is async; poll up to ~2 min
            st, body = http("GET", f"{BASE}/api/documents/?page_size=100")
            png_doc = next((d for d in body.get("results", [])
                            if entry["path"] in str(d.get("original_file_name", ""))
                            or stem in str(d.get("title", ""))), None)
            if png_doc:
                st, detail = http("GET", f"{BASE}/api/documents/{png_doc['id']}/")
                if detail.get("content"):
                    detail_content = detail["content"]
                    delta = content_delta(detail_content, entry["expected_text"])
                    break
            time.sleep(5)
        if delta is not None:
            sm = difflib.SequenceMatcher(
                a=entry["expected_text"].split(), b=detail_content.split())
            word_diff = [
                {"op": op, "expected": entry["expected_text"].split()[i1:i2],
                 "reported": detail_content.split()[j1:j2]}
                for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal"]
            evidence["scanned_png_content_delta"] = {
                **delta, "word_diff": word_diff,
                # Synthetic fixture text only (generated corpus), safe to retain:
                "reported_content": detail_content,
                "expected_text": entry["expected_text"],
            }
            check("337-vs-333 delta characterized (word diff recorded)",
                  delta["raw_len"] == 337 and delta["delta"] == 4 and bool(word_diff),
                  str({"raw_len": delta["raw_len"], "delta": delta["delta"],
                       "word_diff": word_diff}))
        else:
            check("scanned PNG document found", False, "not in API list")
    except Exception as exc:  # record, teardown in finally, exit nonzero
        check("exception", False, f"{type(exc).__name__}: {exc!s:.3000}")
        logs = run([*args, "logs", "--tail", "30", "webserver"], timeout=60)
        evidence["webserver_log_tail"] = (logs.stdout or "")[-2000:]
    finally:
        if not ns.keep:
            r = run([*args, "down", "-v", "--remove-orphans", "--timeout", "60"], timeout=300)
            evidence["teardown_exit"] = r.returncode
            r2 = run(["docker", "ps", "--filter", f"label=com.docker.compose.project={PROJECT}",
                      "--format", "{{.Names}}"])
            evidence["leftover_containers"] = [l for l in r2.stdout.splitlines() if l.strip()]
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
        evidence["checks"] = [{"name": n, "pass": ok, "detail": d} for n, ok, d in checks]
        out = REPO / "benchmarks/mail-rule-imap-evidence.json"
        out.write_text(json.dumps(evidence, indent=2) + "\n")
        print(f"evidence JSON: {out} (secrets/temp intentionally not recorded)")

    ok = all(passed for _, passed, _ in checks) and bool(checks)
    failed = [n for n, p, _ in checks if not p]
    print(f"RESULT: {'PASS' if ok else 'FAIL'} ({len(checks) - len(failed)}/{len(checks)}) failed={failed}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
