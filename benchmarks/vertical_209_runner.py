#!/usr/bin/env python3
"""STAB-07 (#209): disposable vertical runner (Paperless + backend PG).

Boots disposable Paperless project `paperless-209` (loopback 18009) and
disposable Postgres `pg-209` (127.0.0.1:15509), creates synthetic admin +
connector user, writes a temp env file for the backend vertical test,
runs `node --test test/integration/paperless-vertical-209.test.js` in the
backend worktree, then tears down (compose down; pg container rm; own
volumes only). Tokens live in a temp dir, never printed/committed.

Usage:
  python3 benchmarks/vertical_209_runner.py [--backend <path>] [--keep]
Exit 0 only if the backend vertical test passes.
"""
import argparse, json, os, secrets, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STACK = REPO / "stacks/paperless"
PROJECT = "paperless-209"
PG_NAME = "pg-209"
PORT = 18009
PG_PORT = 15509
BASE = f"http://127.0.0.1:{PORT}"

def run(cmd, timeout=300):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

def compose(envfile, *args, timeout=600):
    return run(["docker", "compose", "-p", PROJECT, "--env-file", str(envfile),
                "-f", str(STACK / "compose.yaml"), "--project-directory", str(STACK), *args], timeout=timeout)

def http(method, url, token=None, body=None, content_type=None, host=None, timeout=30):
    req = urllib.request.Request(url, method=method, data=body)
    if token: req.add_header("Authorization", f"Token {token}")
    if content_type: req.add_header("Content-Type", content_type)
    if host: req.add_header("Host", host)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
    except Exception as e: return 0, str(e).encode()

def wait_ready(timeout=300):
    deadline = time.time() + timeout
    while time.time() < deadline:
        status, raw = http("GET", f"{BASE}/accounts/login/", host=f"127.0.0.1:{PORT}")
        if status == 200 and b"sign in" in raw: return True
        time.sleep(5)
    return False

def write_env(tmp: Path) -> Path:
    env = {
        "PAPERLESS_SECRET_KEY": secrets.token_urlsafe(48),
        "PAPERLESS_URL": f"http://localhost:{PORT}", "PAPERLESS_PORT": str(PORT),
        "PAPERLESS_ALLOWED_HOSTS": "localhost,127.0.0.1",
        "POSTGRES_DB": "paperless", "POSTGRES_USER": "paperless",
        "POSTGRES_PASSWORD": secrets.token_urlsafe(32),
        "PAPERLESS_DBHOST": "db", "PAPERLESS_DBNAME": "paperless",
        "PAPERLESS_DBUSER": "paperless",
        "PAPERLESS_REDIS": "redis://broker:6379/0",
        "PAPERLESS_TIME_ZONE": "Europe/Rome",
        "PAPERLESS_OCR_LANGUAGE": "ita+eng", "PAPERLESS_OCR_MODE": "auto",
    }
    env["PAPERLESS_DBPASS"] = env["POSTGRES_PASSWORD"]
    p = tmp / ".env"; p.write_text("\n".join(f"{k}={v}" for k, v in env.items()) + "\n"); return p

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--backend", default="/root/.herdr/worktrees/second-brain-backend/stab209")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    backend = Path(args.backend)

    vols = run(["docker", "volume", "ls", "--format", "{{.Name}}"], timeout=60)
    left = [l for l in vols.stdout.splitlines() if l.startswith(PROJECT + "_")]
    if left:
        print(json.dumps({"fatal": f"leftover volumes {left}; remove disposable project volumes first"})); return 1

    tmp = Path(tempfile.mkdtemp(prefix="vert209-"))
    envfile = write_env(tmp)
    admin_user, admin_pass = "vert209admin", secrets.token_urlsafe(24)
    conn_user, conn_pass = "vert209conn", secrets.token_urlsafe(24)
    ok = False
    try:
        r = compose(envfile, "up", "-d", timeout=600)
        if r.returncode != 0 or not wait_ready(300):
            print(json.dumps({"step": "boot", "verdict": "FAIL", "rc": r.returncode})); return 1
        print(json.dumps({"step": "boot", "verdict": "PASS"}))
        for user, pw in [(admin_user, admin_pass)]:
            r = compose(envfile, "exec", "-T", "webserver", "env",
                        f"DJANGO_SUPERUSER_USERNAME={user}", f"DJANGO_SUPERUSER_PASSWORD={pw}",
                        "DJANGO_SUPERUSER_EMAIL=a@example.test",
                        "python", "manage.py", "createsuperuser", "--noinput", timeout=180)
            if r.returncode != 0:
                print(json.dumps({"step": f"user {user}", "verdict": "FAIL", "rc": r.returncode})); return 1
        tokens = {}
        for name, u, p in [("admin", admin_user, admin_pass)]:
            body = json.dumps({"username": u, "password": p}).encode()
            status, raw = http("POST", f"{BASE}/api/token/", body=body,
                               content_type="application/json", host=f"127.0.0.1:{PORT}")
            tok = json.loads(raw).get("token", "") if status == 200 else ""
            if not tok:
                print(json.dumps({"step": f"token {name}", "verdict": "FAIL", "status": status})); return 1
            tokens[name] = tok
        # Connector user must be a REGULAR user: a superuser token bypasses
        # per-document grants, so revocation would never hide the document.
        status, raw = http("POST", f"{BASE}/api/users/", token=tokens["admin"],
                           body=json.dumps({"username": conn_user, "password": conn_pass}).encode(),
                           content_type="application/json")
        if status not in (200, 201):
            print(json.dumps({"step": "connector user create", "verdict": "FAIL", "status": status})); return 1
        # Regular Paperless users need documents.view_document to list; there
        # are no default groups on a fresh install (verified 2026-12-12),
        # so grant the permission directly via /api/permissions/.
        uid = json.loads(raw).get("id")
        # Paperless API wants the bare codename (verified live 2026-12-12).
        http("PATCH", f"{BASE}/api/users/{uid}/", token=tokens["admin"],
             body=json.dumps({"user_permissions": ["view_document"]}).encode(),
             content_type="application/json")
        body = json.dumps({"username": conn_user, "password": conn_pass}).encode()
        status, raw = http("POST", f"{BASE}/api/token/", body=body,
                           content_type="application/json", host=f"127.0.0.1:{PORT}")
        tok = json.loads(raw).get("token", "") if status == 200 else ""
        if not tok:
            print(json.dumps({"step": "token conn", "verdict": "FAIL", "status": status})); return 1
        tokens["conn"] = tok
        print(json.dumps({"step": "tokens", "verdict": "PASS"}))

        subprocess.run(["docker", "rm", "-f", PG_NAME], capture_output=True, text=True, timeout=60)
        r = run(["docker", "run", "--rm", "-d", "--name", PG_NAME,
                 "-e", "POSTGRES_PASSWORD=synthetic", "-p", f"127.0.0.1:{PG_PORT}:5432", "postgres:16"])
        if r.returncode != 0:
            print(json.dumps({"step": "pg boot", "verdict": "FAIL", "err": r.stderr[:400]})); return 1
        for _ in range(60):
            q = run(["docker", "exec", PG_NAME, "pg_isready", "-U", "postgres"], timeout=30)
            if q.returncode == 0: break
            time.sleep(2)
        print(json.dumps({"step": "pg boot", "verdict": "PASS"}))

        env = dict(os.environ)
        env.update({
            "PAPERLESS_URL": BASE,
            "PAPERLESS_ADMIN_TOKEN": tokens["admin"],
            "PAPERLESS_CONNECTOR_TOKEN": tokens["conn"],
            "TEST_DATABASE_URL": f"postgres://postgres:synthetic@127.0.0.1:{PG_PORT}/postgres",
        })
        r = subprocess.run(["node", "--test", "test/integration/paperless-vertical-209.test.js"],
                           capture_output=True, text=True, timeout=900, cwd=str(backend), env=env)
        sys.stdout.write(r.stdout); sys.stderr.write(r.stderr)
        ok = r.returncode == 0
        print(json.dumps({"step": "vertical test", "verdict": "PASS" if ok else "FAIL", "rc": r.returncode}))
        return 0 if ok else 1
    finally:
        if not args.keep:
            compose(envfile, "down", timeout=300)
            run(["docker", "rm", "-f", PG_NAME], timeout=60)
            vols2 = run(["docker", "volume", "ls", "--format", "{{.Name}}"], timeout=60)
            own = [l for l in vols2.stdout.splitlines() if l.startswith(PROJECT + "_")]
            if own: run(["docker", "volume", "rm", *own], timeout=120)
            try:
                import shutil; shutil.rmtree(tmp, ignore_errors=True)
            except Exception: pass

if __name__ == "__main__":
    raise SystemExit(main())
