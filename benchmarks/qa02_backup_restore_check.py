#!/usr/bin/env python3
"""QA-02 (#286): disposable backup/restore drill for the organizer store
plus a full Paperless stack, reusing benchmarks/e2e_smoke_check.py
(boot/admin/token/export primitives) and the STAB-04 restore guard
(stacks/paperless/restore_guard.py + guarded_restore.sh).

Flow: boot disposable project A -> synthetic admin/token -> organizer
--post (XML invoice with store preservation, native PDF, EML with PDF
attachment, P7M when openssl is available) -> record API checksums ->
document_exporter + guard stamp + host store copy -> teardown A and
remove ONLY project-A volumes -> boot fresh project B (same logical
deployment id) -> guarded restore -> verify counts/checksums/metadata
-> organizer rerun against restored store on B (no duplicate upload)
-> tampered-export refusal -> teardown B, remove B volumes, verify
no disposable volumes remain.

Exit 0 only if every step passes. Secrets are generated in a temp dir
and never printed. Synthetic fixtures only.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from email.message import EmailMessage
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_smoke_check as e2e  # noqa: E402

PORT = 18013
BASE = f"http://127.0.0.1:{PORT}"
PROJ_A, PROJ_B = "qa02a", "qa02b"
DEPLOY_ID = "qa02-deployment"
RESULTS = []


def record(step, verdict, detail=""):
    RESULTS.append({"step": step, "verdict": verdict, "detail": detail})
    print(json.dumps(RESULTS[-1]), flush=True)


def compose(project, envfile, *args, timeout=600):
    e2e.PROJECT = project
    return e2e.compose(project, envfile, *args, timeout=timeout)


def boot(project, envfile, tmp):
    r = compose(project, envfile, "up", "-d", timeout=900)
    ready = r.returncode == 0 and e2e.wait_ready(BASE, timeout=600)
    if not ready:
        return None, f"up_rc={r.returncode} ready={ready}"
    user, pw = "qa02admin", e2e.secrets.token_urlsafe(24)
    r = compose(project, envfile, "exec", "-T", "webserver", "env",
                f"DJANGO_SUPERUSER_USERNAME={user}",
                f"DJANGO_SUPERUSER_PASSWORD={pw}",
                "DJANGO_SUPERUSER_EMAIL=a@example.test",
                "python", "manage.py", "createsuperuser", "--noinput",
                timeout=180)
    if r.returncode != 0:
        return None, f"createsuperuser rc={r.returncode}"
    body = json.dumps({"username": user, "password": pw}).encode()
    status, raw = e2e.http("POST", f"{BASE}/api/token/", body=body,
                           content_type="application/json",
                           host=f"127.0.0.1:{PORT}")
    token = json.loads(raw).get("token", "") if status == 200 else ""
    return token, f"token_status={status}"


def doc_checksums(envfile, project):
    e2e.PROJECT = project
    status, raw = e2e.http("GET", f"{BASE}/api/documents/?page_size=100",
                           token=TOKENHOLDER["token"])
    if status != 200:
        raise RuntimeError(f"doc list failed status={status}")
    out = {}
    for doc in json.loads(raw).get("results", []):
        out[doc["id"]] = {
            "checksum": e2e.db_checksum(envfile, doc["id"]),
            "title": doc.get("title"),
        }
    return out


TOKENHOLDER = {"token": ""}

MINI_XML = (
    "<FatturaElettronica xmlns=\"http://ivaservizi.agenziaentrate.gov.it"
    "/docs/xsd/fatture/v1.2\">"
    "<FatturaElettronicaHeader><CedentePrestatore><DatiAnagrafici>"
    "<Anagrafica><Denominazione>ACME QA02</Denominazione></Anagrafica>"
    "</DatiAnagrafici></CedentePrestatore></FatturaElettronicaHeader>"
    "<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento>"
    "<TipoDocumento>TD01</TipoDocumento><Numero>QA02-1</Numero>"
    "<Data>2026-01-01</Data><TotaleDocumento>10.00</TotaleDocumento>"
    "</DatiGeneraliDocumento></DatiGenerali></FatturaElettronicaBody>"
    "</FatturaElettronica>")



def uploaded_records(stdout):
    """organizer --post prints payload JSON then the uploaded JSON."""
    idx = stdout.rfind('{"uploaded"')
    if idx < 0:
        idx = stdout.rfind('"uploaded"')
        idx = stdout.rfind("{", 0, idx) if idx >= 0 else -1
    if idx < 0:
        return []
    try:
        return json.loads(stdout[idx:])["uploaded"]["metadata_patch"]
    except Exception:
        return []


def organizer_post(args_file, tmp, store, token, positional=False):
    env = dict(os.environ)
    env.update({
        "PAPERLESS_BASE_URL": BASE,
        "PAPERLESS_API_TOKEN": token,
        "PAPERLESS_ORGANIZER_STORE_DIR": str(store),
        "DI_TENANT_BOUNDARY_CLASS": "personal",
        "PEC_ORGANIZER_POLL_TIMEOUT_S": "60",
    })
    cmd = [sys.executable, str(REPO / "scripts/apt/pec_organizer.py")]
    cmd += [str(args_file)] if positional else ["--file", str(args_file)]
    cmd.append("--post")
    r = subprocess.run(cmd, capture_output=True, text=True, env=env,
                       timeout=300, cwd=str(REPO),
                       )
    return r


def down_and_clean(project, envfile):
    errs = []
    r = compose(project, envfile, "down", timeout=300)
    if r.returncode != 0:
        errs.append(f"down_rc={r.returncode}")
    r = e2e.run(["docker", "volume", "ls", "--format", "{{.Name}}"], timeout=60)
    if r.returncode != 0:
        return errs + ["volume_ls_failed"]
    mine = [v for v in r.stdout.splitlines() if v.startswith(project + "_")]
    if mine:
        r = e2e.run(["docker", "volume", "rm", *mine], timeout=120)
        if r.returncode != 0:
            errs.append(f"volume_rm_rc={r.returncode}")
    r = e2e.run(["docker", "volume", "ls", "--format", "{{.Name}}"], timeout=60)
    if r.returncode != 0:
        return errs + ["volume_ls_failed_after_rm"]
    return errs + [v for v in r.stdout.splitlines()
                   if v.startswith(project + "_")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    e2e.PORT, e2e.BASE = PORT, BASE

    vols_r = e2e.run(["docker", "volume", "ls", "--format", "{{.Name}}"],
                     timeout=60)
    if vols_r.returncode != 0:
        record("preflight clean volumes", "FAIL",
               f"docker volume ls rc={vols_r.returncode}")
        record("overall", "FAIL", "preflight")
        return 1
    vols = vols_r.stdout.splitlines()
    mine = [v for v in vols if v.startswith((PROJ_A + "_", PROJ_B + "_"))]
    if mine:
        record("preflight clean volumes", "FAIL",
               f"leftover qa02 volumes {mine}; remove explicitly and re-run")
        record("overall", "FAIL", "preflight leftovers")
        return 1
    record("preflight clean volumes", "PASS", "no leftover qa02 volumes")

    try:
        tmp = Path(tempfile.mkdtemp(prefix="qa02-"))
        envfile = e2e.write_env(tmp, PORT)
        store = tmp / "store"
        fixtures = tmp / "fixtures"
        fixtures.mkdir()
        xml_path = fixtures / "fattura.xml"
        xml_path.write_text(MINI_XML)
        pdf_bytes = e2e.make_native_pdf("QA02SYNTHETIC")
        pdf_path = fixtures / "invoice.pdf"
        pdf_path.write_bytes(pdf_bytes)
        eml_path = fixtures / "pec.eml"
        msg = EmailMessage()
        msg["From"] = "qa02@example.test"
        msg["To"] = "apt@example.test"
        msg["Subject"] = "QA02 synthetic PEC"
        msg.set_content("synthetic pec body QA02SYNTHETIC\n")
        msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf",
                           filename="invoice.pdf")
        eml_path.write_bytes(msg.as_bytes())

    except Exception as exc:
        record("setup", "FAIL", f"{type(exc).__name__}: {exc}")
        shutil.rmtree(tmp, ignore_errors=True)
        record("overall", "FAIL", "setup")
        return 1
    ok = True
    projects_down = False
    try:
        token, detail = boot(PROJ_A, envfile, tmp)
        TOKENHOLDER["token"] = token or ""
        record("boot A + admin/token", "PASS" if token else "FAIL", detail)
        ok &= bool(token)
        if not token:
            raise RuntimeError("boot A failed")

        posts = []
        for label, path, positional in (
                ("xml", xml_path, False), ("pdf", pdf_path, False),
                ("eml", eml_path, True)):
            r = organizer_post(path, tmp, store, token, positional)
            state = "?"
            states = []
            recs = uploaded_records(r.stdout)
            states = [rec.get("state") for rec in recs]
            state = states[0] if states else "?" 
            # EML: raw-eml first-class upload may task_fail (no Gotenberg
            # converter in this stack); attachments must still patch.
            good = (r.returncode == 0
                    and (state == "patched"
                         or (label == "eml" and "patched" in states)))
            posts.append((label, state))
            record(f"organizer post {label}", "PASS" if good else "FAIL",
                   f"rc={r.returncode} states={states} err={r.stderr[-200:]!r}")
            ok &= good

        if shutil.which("openssl"):
            cert = tmp / "cert.pem"
            key = tmp / "key.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                            "-keyout", str(key), "-out", str(cert),
                            "-days", "1", "-nodes", "-subj", "/CN=qa02"],
                           capture_output=True, timeout=60)
            p7m = fixtures / "fattura.xml.p7m"
            r = subprocess.run(
                ["openssl", "smime", "-sign", "-binary", "-in", str(xml_path),
                 "-signer", str(cert), "-inkey", str(key), "-outform", "SMIME",
                 "-out", str(p7m), "-nodetach"],
                capture_output=True, text=True, timeout=60)
            if r.returncode == 0 and p7m.exists():
                # openssl SMIME default is base64; organizer expects DER/CMS
                # binary unwrap path to tolerate or error explicitly. Convert:
                der = fixtures / "fattura.p7m"
                r2 = subprocess.run(
                    ["openssl", "smime", "-sign", "-binary", "-in", str(xml_path),
                     "-signer", str(cert), "-inkey", str(key), "-outform", "DER",
                     "-out", str(der), "-nodetach"],
                    capture_output=True, text=True, timeout=60)
                target = der if r2.returncode == 0 else p7m
                r3 = organizer_post(target, tmp, store, token)
                recs = uploaded_records(r3.stdout)
                state = recs[0].get("state", "?") if recs else "?" 
                record("organizer post p7m", "PASS" if (state == "patched" and r3.returncode == 0) else "FAIL",
                       f"rc={r3.returncode} state={state} err={r3.stderr[-200:]!r}")
                ok &= state == "patched"
            else:
                record("organizer post p7m", "FAIL", f"openssl sign rc={r.returncode}")
                ok = False
        else:
            record("organizer post p7m", "FAIL", "openssl unavailable (P7M required)")
            ok = False

        before = doc_checksums(envfile, PROJ_A)
        sums_ok = len(before) == 4 and all(v["checksum"] for v in before.values())
        record("pre-backup documents", "PASS" if sums_ok else "FAIL",
               f"count={len(before)} checksums={[v['checksum'][:12] if v['checksum'] else None for v in before.values()]}")
        ok &= sums_ok

        # Export inside A, copy out, stamp host-side.
        compose(PROJ_A, envfile, "exec", "-T", "webserver",
                "mkdir", "-p", "/tmp/qa02-export", timeout=60)
        r = compose(PROJ_A, envfile, "exec", "-T", "webserver",
                    "python", "manage.py", "document_exporter",
                    "/tmp/qa02-export", "-c", timeout=600)
        record("exporter", "PASS" if r.returncode == 0 else "FAIL", f"rc={r.returncode}")
        ok &= r.returncode == 0
        export_host = tmp / "export"
        r = compose(PROJ_A, envfile, "cp", "webserver:/tmp/qa02-export",
                    str(export_host), timeout=300)
        record("export copy-out", "PASS" if r.returncode == 0 and export_host.exists() else "FAIL",
               f"rc={r.returncode}")
        ok &= r.returncode == 0 and export_host.exists()
        r = e2e.run([sys.executable, str(REPO / "stacks/paperless/restore_guard.py"),
                     "stamp", "--export-dir", str(export_host),
                     "--deployment-id", DEPLOY_ID], timeout=60)
        record("guard stamp", "PASS" if r.returncode == 0 else "FAIL",
               f"rc={r.returncode} out={r.stdout.strip()[:200]!r}")
        ok &= r.returncode == 0

        store_backup = tmp / "store-backup"
        shutil.copytree(store, store_backup)
        orig_count = sum(1 for _ in (store_backup / "originals").rglob("*") if _.is_file())
        record("store backup", "PASS" if orig_count >= 3 else "FAIL",
               f"originals={orig_count} ledger={(store_backup / 'ingest-ledger.sqlite3').exists()}")
        ok &= orig_count >= 3

        leftovers = down_and_clean(PROJ_A, envfile)
        record("teardown A + volumes", "PASS" if not leftovers else "FAIL",
               f"leftovers={leftovers}")
        ok &= not leftovers

        token_b, detail = boot(PROJ_B, envfile, tmp)
        TOKENHOLDER["token"] = token_b or ""
        record("boot B fresh + admin/token", "PASS" if token_b else "FAIL", detail)
        ok &= bool(token_b)
        if not token_b:
            raise RuntimeError("boot B failed")
        empty = doc_checksums(envfile, PROJ_B)
        record("fresh target empty", "PASS" if not empty else "FAIL", f"count={len(empty)}")
        ok &= not empty

        for name in ("restore_guard.py", "guarded_restore.sh"):
            compose(PROJ_B, envfile, "cp", str(REPO / "stacks/paperless" / name),
                    f"webserver:/usr/src/paperless/{name}", timeout=120)
        compose(PROJ_B, envfile, "cp", str(export_host),
                "webserver:/tmp/qa02-export", timeout=300)
        r = compose(PROJ_B, envfile, "exec", "-T", "webserver", "bash",
                    "/usr/src/paperless/guarded_restore.sh",
                    "/tmp/qa02-export", DEPLOY_ID, str(len(empty)), timeout=900)
        record("guarded restore into B", "PASS" if r.returncode == 0 else "FAIL",
               f"rc={r.returncode} out={(r.stdout or '')[-300:]!r} err={(r.stderr or '')[-300:]!r}")
        ok &= r.returncode == 0

        after = doc_checksums(envfile, PROJ_B)
        before_sums = sorted(v["checksum"] for v in before.values())
        after_sums = sorted(v["checksum"] for v in after.values())
        checks_ok = (len(after) == len(before)
                     and all(v["checksum"] for v in after.values())
                     and before_sums == after_sums
                     and sorted(v.get("title") or "" for v in before.values())
                     == sorted(v.get("title") or "" for v in after.values()))
        record("restored checksums+titles match", "PASS" if checks_ok else "FAIL",
               f"before={len(before)} after={len(after)}")
        ok &= checks_ok

        # Negative: tampered export copy must be refused by the guard check.
        tampered = tmp / "export-tampered"
        shutil.copytree(export_host, tampered)
        victim = next(p for p in tampered.rglob("*") if p.is_file() and p.suffix in (".json", ".txt"))
        data = bytearray(victim.read_bytes())
        data[0] ^= 0xFF
        victim.write_bytes(bytes(data))
        r = e2e.run([sys.executable, str(REPO / "stacks/paperless/restore_guard.py"),
                     "check", "--export-dir", str(tampered),
                     "--target-deployment-id", DEPLOY_ID,
                     "--target-doc-count", "0"], timeout=60)
        refused = r.returncode == 6 and "hash_mismatch" in r.stdout
        record("tampered export refused", "PASS" if refused else "FAIL",
               f"rc={r.returncode} out={r.stdout.strip()[:200]!r}")
        ok &= refused

        # Resume on restored stack + restored store: no duplicate upload.
        restored_store = tmp / "store-restored"
        shutil.copytree(store_backup, restored_store)
        r = organizer_post(xml_path, tmp, restored_store, token_b)
        state, doc_id = "?", None
        recs = uploaded_records(r.stdout)
        if recs:
            state, doc_id = recs[0].get("state"), recs[0].get("document_id")
        after2 = doc_checksums(envfile, PROJ_B)
        import hashlib as _hl
        xml_sha = _hl.sha256(MINI_XML.encode()).hexdigest()
        matches = [json.loads(f.read_text())
                   for f in (restored_store / "associations").glob("*.json")
                   if json.loads(f.read_text()).get("sha256") == xml_sha]
        expected_doc = matches[0].get("document_id") if len(matches) == 1 else None
        resume_ok = (state == "duplicate_preserved"
                     and doc_id is not None and doc_id == expected_doc
                     and doc_id in after and len(after2) == len(after))
        record("organizer resume on restored", "PASS" if resume_ok else "FAIL",
               f"rc={r.returncode} state={state} doc={doc_id} expected={expected_doc} count={len(after2)} err={r.stderr[-200:]!r}")
        ok &= resume_ok
    except Exception as exc:
        record("drill exception", "FAIL", f"{type(exc).__name__}: {exc}")
        ok = False
    finally:
        if args.keep:
            record("teardown", "NOT VERIFIED", "--keep: stacks left running")
            ok = False
        else:
            for proj in (PROJ_B, PROJ_A):
                try:
                    leftovers = down_and_clean(proj, envfile)
                except Exception as exc:
                    leftovers = [f"teardown_exception {type(exc).__name__}: {exc}"]
                record(f"teardown {proj}", "PASS" if not leftovers else "FAIL",
                       f"leftovers={leftovers}")
                ok &= not leftovers
            projects_down = True
            try:
                shutil.rmtree(tmp)
                scrubbed = not tmp.exists()
            except Exception:
                scrubbed = False
            if not scrubbed:
                record("secret scrub", "FAIL", f"tmp still present: {tmp}")
                ok = False
                tmp = Path(str(tmp))
            else:
                record("secret scrub", "PASS", "tmp tree removed")
                tmp = Path("(scrubbed)")
    record("overall", "PASS" if ok else "FAIL", f"tmp={tmp}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
