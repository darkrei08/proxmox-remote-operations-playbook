#!/usr/bin/env python3
"""Supported Paperless deployment entry point (STAB-FU2 #235).

Renders the project's consume source, validates it (canonical
duplicates incl. symlink aliases, ancestor/descendant overlap,
legacy shared `consume/` root) together with any `--also` paths of
deployments already running, then runs `docker compose up...` with
the same command/env used for the render, so the validated path is
the launched path. The flock is held from validation through the
whole `compose up` run so simultaneous institutional startups
serialize their checks. Fail-closed: any render/validation problem
exits 2 before compose is started. Limits: the lock only serializes
startups from this same checkout (lock file in STACK) and `--also`
must enumerate every already-running deployment — omitting one
passes unchecked; relative `--also` paths resolve against STACK.

Trust boundary: this gates the supported path only. An unrestricted
shell/root operator can bypass it with raw `docker compose` - the
guarantee is for deployments launched through this entry point.

Usage:
  up.py -p alpha [--consume-dir PATH] [--also PATH ...] \
        [-f FILE ...] [--env-file F] [-- up -d ...]
"""
from __future__ import annotations

import argparse
import fcntl
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_consume_paths as preflight  # noqa: E402

STACK = Path(__file__).resolve().parent
LOCK_NAME = ".consume-preflight.lock"
# Must exceed render timeout (180s) + compose up timeout (900s): the
# lock is held for the whole startup, a second starter queues here.
LOCK_TIMEOUT_S = 1200


def acquire_lock(path):
    handle = open(path, "a+", encoding="utf-8")
    deadline = time.time() + LOCK_TIMEOUT_S
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return handle
        except BlockingIOError:
            if time.time() >= deadline:
                handle.close()
                raise RuntimeError(f"timed out waiting for lock {path}")
            time.sleep(0.2)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate consume path, then docker compose up.")
    parser.add_argument("-p", "--project", required=True,
                        help="deployment identity (compose project name)")
    parser.add_argument("-f", "--compose-file", action="append",
                        default=None, metavar="FILE")
    parser.add_argument("--env-file", default=None)
    parser.add_argument("--consume-dir", default=None,
                        help="explicit PAPERLESS_CONSUME_DIR for this deployment")
    parser.add_argument("--also", action="append", default=[],
                        metavar="PATH",
                        help="consume path of a deployment already running")
    parser.add_argument("up_args", nargs=argparse.REMAINDER,
                        help="compose up args after -- (default: up -d)")
    args = parser.parse_args(argv)
    project = args.project.strip()
    if not project or "/" in project or project in (".", ".."):
        print(f"ERROR: invalid deployment identity: {args.project!r}",
              file=sys.stderr)
        return 2
    up_args = list(args.up_args)
    if up_args and up_args[0] == "--":
        up_args = up_args[1:]
    if not up_args:
        up_args = ["up", "-d"]
    if up_args[0] != "up":
        print(f"ERROR: expected 'up' arguments, got {up_args[0]!r}",
              file=sys.stderr)
        return 2
    lock = None
    try:
        lock = acquire_lock(STACK / LOCK_NAME)
        source = preflight.render_consume_source(
            STACK, project, files=args.compose_file,
            env_file=args.env_file, consume_dir=args.consume_dir)
        candidates = [source, *args.also]
        errors = preflight.validate(
            candidates, legacy_root=str(STACK / "consume"),
            base=str(STACK))
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 2
        print(f"consume OK: {preflight.canonicalize(source)}")
        cmd = preflight.compose_command(
            STACK, project, files=args.compose_file,
            env_file=args.env_file)
        cmd += up_args
        return subprocess.run(
            cmd, cwd=str(STACK), timeout=900,
            env=preflight.compose_env(args.consume_dir)).returncode
    except (RuntimeError, subprocess.SubprocessError, OSError, ValueError,
            KeyError, TypeError, AttributeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    finally:
        if lock is not None:
            lock.close()


if __name__ == "__main__":
    sys.exit(main())
