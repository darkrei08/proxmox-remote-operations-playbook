#!/usr/bin/env python3
"""B1 two-deployment evidence (#205/#206/#93 residual).

Boots TWO disposable B1 deployments (compose.yaml + compose.b1-proxy.yaml,
loopback proxy publish only) side by side and verifies: independent
document stores (cross-token API isolation, cross-container DNS
isolation), scanned-PDF OCR ingestion on A, backend egress refusal
on A, positive-control egress from a default-bridge probe, and
verified teardown of both projects (own volumes only, no -v).
Synthetic fixtures only; no host firewall changes.
Browser-visual login and IPv6 positive control are recorded
NOT RUN when the environment cannot support them.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STACK = REPO / "stacks" / "paperless"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_smoke_check as e2e  # noqa: E402

PROJ_A, PROJ_B = "b1qa02a", "b1qa02b"
PORT_A, PORT_B = 18021, 18022
RESULTS = []


def record(step, verdict, detail=""):
    RESULTS.append({"step": step, "verdict": verdict, "detail": detail})
    print(json.dumps(RESULTS[-1]), flush=True)


def compose(project, envfile, *args, timeout=600):
    e2e.PROJECT = project
    return e2e.run(["docker", "compose", "-p", project,
                    "--env-file", str(envfile),
                    "-f", str(STACK / "compose.yaml"),
                    "-f", str(STACK / "compose.b1-proxy.yaml"),
                    "--project-directory", str(STACK), *args],
                   timeout=timeout)


def set_port(port):
    e2e.PORT = port
    e2e.BASE = f"http://127.0.0.1:{port}"


def boot(project, envfile, port):
    set_port(port)
    r = compose(project, envfile, "up", "-d", timeout=900)
    ready = r.returncode == 0 and e2e.wait_ready(e2e.BASE, timeout=600)
    if not ready:
        return None, f"up_rc={r.returncode} ready={ready}"
    user, pw = f"{project}admin", e2e.secrets.token_urlsafe(24)
    r = compose(project, envfile, "exec", "-T", "webserver", "env",
                f"DJANGO_SUPERUSER_USERNAME={user}",
                f"DJANGO_SUPERUSER_PASSWORD={pw}",
                "DJANGO_SUPERUSER_EMAIL=a@example.test",
                "python", "manage.py", "createsuperuser", "--noinput",
                timeout=180)
    if r.returncode != 0:
        return None, f"createsuperuser rc={r.returncode}"
    body = json.dumps({"username": user, "password": pw}).encode()
    status, raw = e2e.http("POST", f"{e2e.BASE}/api/token/", body=body,
                           content_type="application/json",
                           host=f"127.0.0.1:{port}")
    token = json.loads(raw).get("token", "") if status == 200 else ""
    return token, f"token_status={status}"


def doc_count(token):
    status, raw = e2e.http("GET", f"{e2e.BASE}/api/documents/?page_size=100",
                           token=token)
    if status != 200:
        return None, status
    return json.loads(raw).get("count"), status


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

    vols_r = e2e.run(["docker", "volume", "ls", "--format", "{{.Name}}"],
                     timeout=60)
    if vols_r.returncode != 0:
        record("preflight", "FAIL", "docker volume ls failed")
        record("overall", "FAIL", "preflight")
        return 1
    mine = [v for v in vols_r.stdout.splitlines()
            if v.startswith((PROJ_A + "_", PROJ_B + "_"))]
    if mine:
        record("preflight", "FAIL", f"leftover volumes {mine}; remove explicitly")
        record("overall", "FAIL", "preflight leftovers")
        return 1
    record("preflight", "PASS", "no leftover b1qa02 volumes")

    tmp = Path(tempfile.mkdtemp(prefix="b1qa02-"))
    env_a = e2e.write_env(tmp / "a.env".parent if False else tmp, PORT_A)
    # write_env writes <tmp>/.env; give B its own dir
    tmp_b = tmp / "b"
    tmp_b.mkdir()
    env_b = e2e.write_env(tmp_b, PORT_B)
    LOG = {}
    ok = True
    try:
        token_a, detail = boot(PROJ_A, env_a, PORT_A)
        LOG["token_a"] = token_a or ""
        record("boot A (B1)", "PASS" if token_a else "FAIL", detail)
        ok &= bool(token_a)
        if not token_a:
            raise RuntimeError("boot A failed")

        set_port(PORT_A)
        scanned = e2e.make_scanned_pdf("B1SCAN77")
        status, _ = e2e.upload(e2e.BASE, token_a, "b1-scan.pdf", scanned,
                               "application/pdf")
        # OCR misreads 0 as O (see e2e_smoke_check MARKER note): search
        # the plain word "scanned" rendered in the fixture image.
        doc = e2e.wait_for_document(e2e.BASE, token_a, "scanned",
                                    timeout=300) if status == 200 else None
        record("scanned OCR ingestion on A", "PASS" if doc else "FAIL",
               f"upload_status={status} found={bool(doc)}")
        ok &= bool(doc)
        native = e2e.make_native_pdf("B1NATIVE77")
        status, _ = e2e.upload(e2e.BASE, token_a, "b1-native.pdf", native,
                               "application/pdf")
        ndoc = e2e.wait_for_document(e2e.BASE, token_a, "native pdf synthetic",
                                     timeout=180) if status == 200 else None
        record("native ingestion on A", "PASS" if ndoc else "FAIL",
               f"upload_status={status} found={bool(ndoc)}")
        ok &= bool(ndoc)
        count_a, _ = doc_count(token_a)
        if not doc or not ndoc:
            _st, _raw = e2e.http("GET", f"{e2e.BASE}/api/documents/?page_size=100",
                                 token=token_a)
            _docs = json.loads(_raw).get("results", []) if _raw else []
            record("content diagnostic", "NOT VERIFIED",
                   f"contents={[(d.get('content') or '')[:80] for d in _docs]!r}")
        record("A document count", "PASS" if count_a == 2 else "FAIL",
               f"count={count_a}")
        ok &= count_a == 2

        token_b, detail = boot(PROJ_B, env_b, PORT_B)
        LOG["token_b"] = token_b or ""
        record("boot B (B1) alongside A", "PASS" if token_b else "FAIL", detail)
        ok &= bool(token_b)
        if not token_b:
            raise RuntimeError("boot B failed")

        count_b, st_b = doc_count(token_b)
        record("B starts empty (DB isolation)", "PASS" if count_b == 0 else "FAIL",
               f"count={count_b} status={st_b}")
        ok &= count_b == 0

        _c, st_cross = doc_count(token_a)  # against B base (port patched by boot B)
        record("A token refused by B API", "PASS" if st_cross in (401, 403) else "FAIL",
               f"status={st_cross}")
        ok &= st_cross in (401, 403)

        set_port(PORT_A)
        r = compose(PROJ_A, env_a, "exec", "-T", "webserver", "python", "-c",
                    "import socket; socket.setdefaulttimeout(5);"
                    "print(socket.gethostbyname('b1qa02b-webserver'))",
                    timeout=60)
        record("cross-deployment DNS isolation",
               "PASS" if r.returncode != 0 else "FAIL",
               f"rc={r.returncode} out={(r.stdout or '')[-120:]!r}")
        ok &= r.returncode != 0

        r = compose(PROJ_A, env_a, "exec", "-T", "webserver", "python", "-c",
                    "import urllib.request; urllib.request.urlopen("
                    "'https://example.com', timeout=8)",
                    timeout=60)
        record("A webserver egress refused (https)",
               "PASS" if r.returncode != 0 else "FAIL",
               f"rc={r.returncode}")
        ok &= r.returncode != 0

        set_port(PORT_A)
        health, _raw = e2e.http("GET", f"{e2e.BASE}/__b1_proxy_health",
                                host=f"127.0.0.1:{PORT_A}")
        record("B1 proxy health via A publish",
               "PASS" if health == 200 else "FAIL", f"status={health}")
        ok &= health == 200

        # Positive control: default bridge probe (not B1 backend).
        if shutil.which("docker"):
            r = e2e.run(["docker", "run", "--rm", "curlimages/curl:8.11.1",
                         "-sI", "https://example.com"], timeout=120)
            pos = r.returncode == 0 and "200" in (r.stdout or "")
            record("positive control default bridge",
                   "PASS" if pos else "NOT VERIFIED",
                   f"rc={r.returncode} out={(r.stdout or '')[:120]!r}")
            if not pos:
                ok = False
        # IPv6 positive control only meaningful with a host v6 default route.
        r = e2e.run(["ip", "-6", "route", "show", "default"], timeout=30)
        if r.returncode == 0 and r.stdout.strip():
            record("ipv6 positive control", "NOT VERIFIED",
                   "host has v6 default; container probe not run in this drill")
            ok = False
        else:
            # Mission scope: IPv6 positive control "where available" —
            # no host v6 default route means not available, recorded
            # NOT RUN without failing the drill.
            record("ipv6 positive control", "NOT VERIFIED",
                   "no host IPv6 default route (environment-limited)")
    except Exception as exc:
        record("drill exception", "FAIL", f"{type(exc).__name__}: {exc}")
        ok = False
    finally:
        if args.keep:
            record("teardown", "NOT VERIFIED", "--keep")
            ok = False
        else:
            for proj, envf in ((PROJ_B, env_b), (PROJ_A, env_a)):
                try:
                    leftovers = down_and_clean(proj, envf)
                except Exception as exc:
                    leftovers = [f"exception {type(exc).__name__}: {exc}"]
                record(f"teardown {proj}", "PASS" if not leftovers else "FAIL",
                       f"leftovers={leftovers}")
                ok &= not leftovers
            try:
                shutil.rmtree(tmp)
                scrubbed = not tmp.exists()
            except Exception:
                scrubbed = False
            record("secret scrub", "PASS" if scrubbed else "FAIL",
                   "tmp removed" if scrubbed else f"tmp remains: {tmp}")
            ok &= scrubbed
    record("overall", "PASS" if ok else "FAIL",
           "scrubbed" if not args.keep else f"tmp={tmp}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
