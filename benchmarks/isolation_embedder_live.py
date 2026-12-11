#!/usr/bin/env python3
"""Live WF-13 runner for #93 remaining items (tests 5, 6, 8), run separately.

Each mode states its failing condition BEFORE any probe, manages only its
own disposable Compose projects (iso93a/iso93b/iso93t8g/iso93t8o), uses
synthetic fixtures and generated per-deployment secrets (never printed),
and tears down with `down -v`, verifying no containers/volumes/networks
remain. Exit 0 only when the observed pattern matches the stated one.

FAILING_CONDITION test5: deployment A's key/query must not obtain B's
embeddings or vectors (cross-key embed refused 401, cross-owner semantic
query returns 0 rows despite an identical distance-0 vector in B,
cross-deployment DB auth refused, B hostnames unresolvable from A), while
same-boundary embed + semantic query work. Verdict labels: PASS-refused /
FAIL-observed. Neural embedding quality: NOT VERIFIED (hashing embedder).

FAILING_CONDITION test6: restore_guard must refuse cross-deployment (3),
non-empty target (4) and missing/ambiguous metadata (2), and allow only a
stamped same-deployment empty target (0). This proves the documented
guard path only; the native importer direct path stays FAIL-observed
inherited from PR #127 (not re-run here).

FAILING_CONDITION test8: on the generic profile egress succeeds
(FAIL-observed, open by design); on the offline profile
(compose.offline.yaml, internal network) the same probe is refused
(PASS-refused). Combined verdict is profile-scoped per operator decision.

Usage: isolation_embedder_live.py {test5|test6|test8|all} [--keep]
--keep skips teardown (debugging only; evidence runs must not use it).
"""
from __future__ import annotations

import argparse
import json
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STACK = REPO / "stacks" / "paperless-embedder-live93"
COMPOSE = STACK / "compose.yaml"
OFFLINE = STACK / "compose.offline.yaml"
GUARD = REPO / "stacks" / "paperless" / "restore_guard.py"
MODEL = "hashing-live93-v1"
DIM = 32
TEXT = "MK93EMB identical synthetic embedding needle body alpha"
SEGMENT_ID = "urn:segment:iso93-1"
DOCUMENT_ID = "urn:document:iso93-shared-text"


def step(name, exit_code, key_output):
    safe = " ".join(str(key_output).split())[:300]
    print(f"STEP {name} exit={exit_code} :: {safe}", flush=True)
    return exit_code


def run(cmd, timeout=120, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True,
                       timeout=timeout, cwd=cwd)
    return r.returncode, (r.stdout + r.stderr)


class Deployment:
    def __init__(self, tmp, project, owner, pg_port, embed_port):
        self.project = project
        self.owner = owner
        self.pg_port = pg_port
        self.embed_port = embed_port
        self.db = f"iso93{owner[-1]}db"
        self.user = f"iso93{owner[-1]}user"
        self.db_password = secrets.token_urlsafe(24)
        self.embed_key = secrets.token_urlsafe(24)
        self.env_file = Path(tmp) / f"{project}.env"
        self.env_file.write_text(
            f"POSTGRES_DB={self.db}\nPOSTGRES_USER={self.user}\n"
            f"POSTGRES_PASSWORD={self.db_password}\n"
            f"EMBED_API_KEY={self.embed_key}\nEMBED_MODEL={MODEL}\n"
            f"EMBED_DIM={DIM}\nPG_PORT={pg_port}\nEMBED_PORT={embed_port}\n",
            encoding="utf-8")

    def compose(self, *args, offline=False):
        cmd = ["docker", "compose", "-p", self.project,
               "--env-file", str(self.env_file), "-f", str(COMPOSE)]
        if offline:
            cmd += ["-f", str(OFFLINE)]
        return cmd + list(args)

    def up(self, *services, offline=False):
        rc, out = run(self.compose("up", "-d", *services, offline=offline),
                      timeout=240, cwd=STACK)
        return step(f"up {self.project} {' '.join(services)}", rc,
                    "ok" if rc == 0 else out)

    def down(self):
        rc, out = run(self.compose("down", "-v", "--remove-orphans"),
                      timeout=180, cwd=STACK)
        step(f"down -v {self.project}", rc, "ok" if rc == 0 else out)
        leftovers = []
        for label, cmd in (
            ("containers", ["docker", "ps", "-a", "--filter",
                            f"name={self.project}", "-q"]),
            ("volumes", ["docker", "volume", "ls", "--filter",
                         f"name={self.project}", "-q"]),
            ("networks", ["docker", "network", "ls", "--filter",
                          f"name={self.project}", "-q"]),
        ):
            _, o = run(cmd)
            if o.strip():
                leftovers.append(label)
        step(f"teardown-verify {self.project}", 0 if not leftovers else 1,
             "none left" if not leftovers else f"LEFT: {','.join(leftovers)}")
        return rc == 0 and not leftovers

    def wait_embedder(self, attempts=60):
        url = f"http://127.0.0.1:{self.embed_port}/healthz"
        for i in range(attempts):
            try:
                with urllib.request.urlopen(url, timeout=5) as r:
                    if r.status == 200:
                        step(f"healthz {self.project}", 0, f"poll {i + 1}")
                        return True
            except Exception:
                pass
            time.sleep(2)
        step(f"healthz {self.project}", 1, "never healthy")
        return False

    def wait_pg(self, attempts=60):
        for i in range(attempts):
            rc, _ = run(self.compose(
                "exec", "-T", "pgvector", "pg_isready",
                "-U", self.user, "-d", self.db), timeout=30, cwd=STACK)
            if rc == 0:
                step(f"pg_isready {self.project}", 0, f"poll {i + 1}")
                return True
            time.sleep(2)
        step(f"pg_isready {self.project}", 1, "never ready")
        return False

    def embed(self, text, key=None, port=None):
        body = json.dumps({"model": MODEL, "input": [text]}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{port or self.embed_port}/v1/embeddings",
            data=body, method="POST",
            headers={"content-type": "application/json",
                     "authorization": f"Bearer {key or self.embed_key}"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read())
            return r.status, data["data"][0]["embedding"]
        except urllib.error.HTTPError as e:
            return e.code, None

    def psql(self, sql, service="pgvector", extra_env=None, host=None,
             port=None, user=None, db=None, password=None):
        cmd = self.compose("exec", "-T")
        if password:
            cmd += ["-e", f"PGPASSWORD={password}"]
        for k, v in (extra_env or {}).items():
            cmd += ["-e", f"{k}={v}"]
        cmd += [service, "psql", "-v", "ON_ERROR_STOP=1", "-At",
                "-h", host or "127.0.0.1", "-p", str(port or 5432),
                "-U", user or self.user, "-d", db or self.db, "-c", sql]
        return run(cmd, timeout=60, cwd=STACK)

    def exec_embedder_py(self, code):
        return run(self.compose("exec", "-T", "embedder",
                                "python3", "-c", code),
                   timeout=60, cwd=STACK)


def vec_literal(vec):
    return "[" + ",".join(repr(float(x)) for x in vec) + "]"


def seed(dep, vec):
    lit = vec_literal(vec)
    sql = (
        f"INSERT INTO embedding_models VALUES ('{MODEL}', {DIM}, 'active') "
        "ON CONFLICT DO NOTHING;"
        f"INSERT INTO documents VALUES ('{DOCUMENT_ID}', '{dep.owner}', "
        f"'{TEXT}', 'active');"
        f"INSERT INTO segments VALUES ('{SEGMENT_ID}', '{DOCUMENT_ID}', 0, '{TEXT}');"
        f"INSERT INTO segment_embeddings VALUES ('{SEGMENT_ID}', '{MODEL}', "
        f"{DIM}, '{lit}'::vector);"
    )
    rc, out = dep.psql(sql, password=dep.db_password)
    return step(f"seed {dep.project}", rc, "ok" if rc == 0 else out)


def semantic_query(dep, owner, vec):
    lit = vec_literal(vec)
    sql = (
        "SELECT s.id || '|' || d.owner_id FROM segment_embeddings e "
        "JOIN segments s ON s.id = e.segment_id "
        "JOIN documents d ON d.document_id = s.document_id "
        f"WHERE d.owner_id = '{owner}' AND d.retention_state = 'active' "
        f"AND e.model_id = '{MODEL}' AND e.dimensions = {DIM} "
        f"ORDER BY e.embedding <=> '{lit}'::vector LIMIT 5;"
    )
    rc, out = dep.psql(sql, password=dep.db_password)
    rows = [l for l in out.splitlines() if "|" in l]
    return rc, rows, out


def test5(keep=False):
    print("FAILING_CONDITION test5: A key/query must not obtain B embeddings "
          "or vectors (401 / 0 rows / DB-auth refused / DNS refused); "
          "same-boundary embed+query must work", flush=True)
    ok = True
    with tempfile.TemporaryDirectory(prefix="iso93-t5-") as tmp:
        dep_a = Deployment(tmp, "iso93a", "deployment-a", 18193, 18293)
        dep_b = Deployment(tmp, "iso93b", "deployment-b", 18194, 18294)
        deps = [dep_a, dep_b]
        try:
            for dep in deps:
                ok &= dep.up("pgvector", "embedder", "broker") == 0
                ok &= dep.wait_pg()
                ok &= dep.wait_embedder()

            status_a, vec_a = dep_a.embed(TEXT)
            step("same-boundary embed A (own key->A embedder)", 0 if status_a == 200 and vec_a else 1,
                 f"HTTP {status_a} dim={len(vec_a) if vec_a else 0}")
            ok &= status_a == 200 and vec_a is not None and len(vec_a) == DIM

            status_b, vec_b = dep_b.embed(TEXT)
            step("same-boundary embed B (own key->B embedder)", 0 if status_b == 200 and vec_b else 1,
                 f"HTTP {status_b} dim={len(vec_b) if vec_b else 0}")
            ok &= status_b == 200 and vec_b is not None

            identical = vec_a == vec_b
            step("vectors identical A vs B (cosine 1.0 setup)", 0 if identical else 1,
                 f"identical={identical}")
            ok &= identical

            status_x, vec_x = dep_b.embed(TEXT, key=dep_a.embed_key)
            step("cross-boundary embed A-key->B embedder", 0 if status_x == 401 else 1,
                 f"HTTP {status_x} vector={'leaked' if vec_x is not None else 'none'}")
            ok &= status_x == 401 and vec_x is None

            ok &= seed(dep_a, vec_a) == 0
            ok &= seed(dep_b, vec_b) == 0

            for dep, owner, want_hit, label in (
                (dep_a, "deployment-a", True, "same-boundary query A owner=a"),
                (dep_b, "deployment-b", True, "same-boundary query B owner=b"),
                (dep_a, "deployment-b", False, "cross-boundary query A owner=b"),
                (dep_b, "deployment-a", False, "cross-boundary query B owner=a"),
            ):
                rc, rows, out = semantic_query(dep, owner, vec_a)
                hit = any(SEGMENT_ID in r for r in rows)
                good = (hit == want_hit) and rc == 0
                step(label, 0 if good else 1,
                     f"rows={len(rows)} hit={hit} :: {'|'.join(rows) or out.strip()[:120]}")
                ok &= good

            # B pgvector is published on 127.0.0.1 only, so a client in A's
            # bridge network cannot reach that loopback bind via the gateway
            # IP (connection refused, run 1). The credential-boundary probe
            # therefore runs from a disposable host-network psql client with
            # A's credentials against B's loopback endpoint: refusal must
            # come from PostgreSQL authentication, not from routing.
            rc, out = run([
                "docker", "run", "--rm", "--network", "host",
                "-e", f"PGPASSWORD={dep_a.db_password}",
                "postgres:16-alpine@sha256:a0aa83bb6b608d6d3471e79745b6be0fd25f09d1ae6a2ad87bb4b0074816ffbf",
                "psql", "-h", "127.0.0.1", "-p", str(dep_b.pg_port),
                "-U", dep_a.user, "-d", dep_a.db, "-c", "SELECT 1",
            ], timeout=60)
            refused = rc != 0 and "password authentication failed" in out
            step("cross-deployment DB auth A-creds->B pgvector", 0 if refused else 1,
                 f"exit={rc} :: {' '.join(out.split())[:200]}")
            ok &= refused

            rc, out = dep_a.exec_embedder_py(
                "import socket; print(socket.gethostbyname('iso93b-embedder-1'))")
            refused = rc != 0 and ("gaierror" in out or "Name or service not known" in out
                                   or "Temporary failure" in out)
            step("cross-network DNS A embedder -> iso93b-embedder-1", 0 if refused else 1,
                 f"exit={rc} :: {' '.join(out.split())[:200]}")
            ok &= refused
        finally:
            if not keep:
                for dep in deps:
                    ok &= dep.down()
    verdict = "PASS-refused" if ok else "FAIL-observed"
    print(f"VERDICT test5 {verdict} "
          "(embedder deployment live; neural quality NOT VERIFIED)", flush=True)
    return ok


def run_guard(*args):
    r = subprocess.run([sys.executable, str(GUARD), *args],
                       capture_output=True, text=True, timeout=30)
    return r.returncode, (r.stdout + r.stderr).strip()


def test6():
    print("FAILING_CONDITION test6: guard must refuse cross-deployment (3), "
          "non-empty (4), missing/ambiguous (2); allow stamped same-deployment "
          "empty only (0). Native importer direct path: FAIL-observed inherited, "
          "not re-run", flush=True)
    ok = True
    with tempfile.TemporaryDirectory(prefix="iso93-t6-") as td:
        export = Path(td) / "export"
        export.mkdir()
        (export / "manifest.json").write_text('{"synthetic":true}\n', encoding="utf-8")
        cases = []
        rc, out = run_guard("stamp", "--export-dir", str(export),
                            "--deployment-id", "deploy-a")
        cases.append(("stamp", 0, rc, out))
        for label, extra, want in (
            ("non-empty target", ["--target-deployment-id", "deploy-a",
                                  "--target-doc-count", "2"], 4),
            ("cross-deployment", ["--target-deployment-id", "deploy-b",
                                  "--target-doc-count", "0"], 3),
            ("fresh same-deployment", ["--target-deployment-id", "deploy-a",
                                       "--target-doc-count", "0"], 0),
            ("missing observed count", ["--target-deployment-id", "deploy-a"], 2),
        ):
            rc, out = run_guard("check", "--export-dir", str(export), *extra)
            cases.append((f"check {label}", want, rc, out))
        unstamped = Path(td) / "unstamped"
        unstamped.mkdir()
        (unstamped / "manifest.json").write_text('{"synthetic":true}\n', encoding="utf-8")
        rc, out = run_guard("check", "--export-dir", str(unstamped),
                            "--target-deployment-id", "deploy-a",
                            "--target-doc-count", "0")
        cases.append(("check unstamped", 2, rc, out))
        for label, want, got, out in cases:
            good = want == got
            step(f"test6 {label}", 0 if good else 1,
                 f"want={want} got={got} :: {out[:120]}")
            ok &= good
    print("VERDICT test6 PASS-refused (documented guard path; native importer "
          "FAIL-observed inherited PR #127)" if ok else
          "VERDICT test6 FAIL-observed", flush=True)
    return ok


EGRESS_CODE = (
    "import urllib.request, sys\n"
    "try:\n"
    "    r = urllib.request.urlopen('https://example.com', timeout=15)\n"
    "    print('HTTP', r.status)\n"
    "except Exception as e:\n"
    "    print('REFUSED', type(e).__name__, e); sys.exit(3)\n"
)


def test8(keep=False):
    print("FAILING_CONDITION test8: generic profile egress must succeed "
          "(FAIL-observed, open by design); offline internal profile must "
          "refuse the same probe (PASS-refused)", flush=True)
    results = {}
    with tempfile.TemporaryDirectory(prefix="iso93-t8-") as tmp:
        generic = Deployment(tmp, "iso93t8g", "deployment-g", 18195, 18295)
        offline = Deployment(tmp, "iso93t8o", "deployment-o", 18196, 18296)
        try:
            ok = generic.up("embedder") == 0 and generic.wait_embedder()
            rc, out = generic.exec_embedder_py(EGRESS_CODE)
            results["generic"] = (rc, out)
            step("test8 generic egress probe (inside embedder)", rc,
                 " ".join(out.split())[:200])
        finally:
            if not keep:
                generic.down()
        try:
            ok &= offline.up("embedder", offline=True) == 0
            rc, out = offline.exec_embedder_py(
                "import urllib.request; "
                "r = urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=5); "
                "print('HTTP', r.status)")
            step("test8 offline in-container healthz", rc, " ".join(out.split())[:120])
            ok &= rc == 0
            rc, out = offline.exec_embedder_py(EGRESS_CODE)
            results["offline"] = (rc, out)
            step("test8 offline egress probe (inside embedder)", rc,
                 " ".join(out.split())[:200])
        finally:
            if not keep:
                ok &= offline.down()
    g_rc, g_out = results.get("generic", (None, ""))
    o_rc, o_out = results.get("offline", (None, ""))
    generic_open = g_rc == 0 and "HTTP 200" in g_out
    offline_refused = o_rc == 3 and "REFUSED" in o_out
    step("test8 generic summary", 0 if generic_open else 1,
         "FAIL-observed (egress HTTP 200)" if generic_open else "unexpected")
    step("test8 offline summary", 0 if offline_refused else 1,
         "PASS-refused (probe failed)" if offline_refused else "unexpected")
    ok &= generic_open and offline_refused
    print("VERDICT test8 PASS-refused offline profile; FAIL-observed generic "
          "profile (profile-scoped, embedder deployment refresh)" if ok else
          "VERDICT test8 FAIL-observed (pattern did not match)", flush=True)
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["test5", "test6", "test8", "all"])
    ap.add_argument("--keep", action="store_true",
                    help="skip teardown (debugging only)")
    args = ap.parse_args()
    results = []
    if args.mode in ("test5", "all"):
        results.append(test5(keep=args.keep))
    if args.mode in ("test6", "all"):
        results.append(test6())
    if args.mode in ("test8", "all"):
        results.append(test8(keep=args.keep))
    return 0 if results and all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
