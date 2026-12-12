#!/usr/bin/env python3
"""Preflight check for Paperless consume directories (STAB-FU #233).

Deployment entry point guard, run before `docker compose up` whenever
PAPERLESS_CONSUME_DIR is set explicitly (institutional deployments):
canonicalizes every candidate path (symlinks resolved) and refuses
empty paths, the filesystem root, duplicates (including symlink
aliases of one directory), and — with --legacy-root — the legacy
shared bare `consume/` directory itself.

Generic installs need no run: the Compose default derives
`consume/<compose-project>` per deployment (see compose.yaml).

Exit: 0 all paths valid and distinct; 2 any error (reasons on stderr).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def canonicalize(path, base=None):
    """Resolve `path` against `base` (or cwd) with symlinks resolved."""
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = (Path(base) if base else Path.cwd()) / p
    return p.resolve()


def validate(paths, *, legacy_root=None, base=None):
    """Return a list of error strings; empty means all paths are usable."""
    errors = []
    seen = {}
    legacy = canonicalize(legacy_root, base) if legacy_root else None
    for raw in paths:
        if not str(raw).strip():
            errors.append("empty consume path")
            continue
        canonical = canonicalize(raw, base)
        if str(canonical) == "/":
            errors.append(f"refusing filesystem root as consume path: {raw!r}")
        elif legacy is not None and canonical == legacy:
            errors.append(
                f"consume path equals legacy shared directory: {canonical}")
        if canonical in seen:
            errors.append(
                f"duplicate consume path: {canonical} "
                f"(from {seen[canonical]!r} and {str(raw)!r})")
        else:
            seen[canonical] = str(raw)
    canonicals = list(seen)
    for i, first in enumerate(canonicals):
        for second in canonicals[i + 1:]:
            if first.is_relative_to(second):
                errors.append(
                    f"nested consume paths overlap: {first} inside {second}")
            elif second.is_relative_to(first):
                errors.append(
                    f"nested consume paths overlap: {second} inside {first}")
    return errors


def compose_env(consume_dir=None):
    """Env for every compose invocation of one deployment.

    Ambient PAPERLESS_CONSUME_DIR/COMPOSE_PROJECT_NAME are stripped so
    the shell cannot silently override the validated path; the
    explicit consume_dir (if any) is set instead. Render and the real
    `compose up` MUST share this env, otherwise the validated path is
    not the launched path.
    """
    env = {k: v for k, v in os.environ.items()
           if k not in ("PAPERLESS_CONSUME_DIR", "COMPOSE_PROJECT_NAME")}
    if consume_dir is not None:
        env["PAPERLESS_CONSUME_DIR"] = str(consume_dir)
    return env


def compose_command(compose_dir, project, files=None, env_file=None):
    """Compose command prefix shared by render and `compose up`."""
    compose_dir = Path(compose_dir)
    cmd = ["docker", "compose", "-p", project,
           "--env-file", str(env_file or compose_dir / ".env.example")]
    for name in files or ["compose.yaml"]:
        cmd += ["-f", str(compose_dir / name)]
    return cmd


def render_consume_source(compose_dir, project, files=None,
                          env_file=None, consume_dir=None):
    """Render one project's consume host source via compose config.

    Fail-closed: raises RuntimeError on any render/parse problem.
    Only placeholder env files are used by the test suite; values of
    secrets are never printed (render output is parsed in-process).
    """
    compose_dir = Path(compose_dir)
    cmd = compose_command(compose_dir, project, files=files,
                          env_file=env_file)
    cmd += ["config", "--format", "json"]
    result = subprocess.run(cmd, capture_output=True, text=True,
                            timeout=180, env=compose_env(consume_dir),
                            cwd=str(compose_dir))
    if result.returncode != 0:
        raise RuntimeError(
            f"compose render failed for project {project!r} "
            f"(rc={result.returncode}): {result.stderr.strip()[:300]}")
    try:
        config = json.loads(result.stdout)
        volumes = config["services"]["webserver"]["volumes"]
        for volume in volumes:
            if volume.get("target") == "/usr/src/paperless/consume":
                return volume["source"]
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise RuntimeError(
            f"malformed compose render for project {project!r}: {exc}") \
            from exc
    raise RuntimeError(f"no consume volume rendered for project {project!r}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Refuse duplicate/ambiguous Paperless consume paths.")
    parser.add_argument("paths", nargs="*", metavar="PATH",
                        help="candidate consume directory per deployment")
    parser.add_argument("--legacy-root", default=None,
                        help="legacy shared consume dir to refuse exactly")
    parser.add_argument("--base", default=None,
                        help="base for relative paths (default: cwd)")
    parser.add_argument("--render-project", action="append", default=[],
                        metavar="NAME",
                        help="render this compose project's consume source")
    parser.add_argument("--compose-dir",
                        default=str(Path(__file__).resolve().parent),
                        help="stack directory for renders")
    parser.add_argument("--compose-file", action="append", default=None,
                        metavar="FILE", help="compose file (repeatable)")
    parser.add_argument("--env-file", default=None,
                        help="env file for renders (default .env.example)")
    parser.add_argument("--consume-dir-for", action="append", default=[],
                        metavar="NAME=PATH",
                        help="explicit PAPERLESS_CONSUME_DIR per rendered project")
    args = parser.parse_args(argv)
    if not args.paths and not args.render_project:
        parser.error("give at least one PATH or --render-project")
    candidates = list(args.paths)
    consume_for = {}
    for item in args.consume_dir_for:
        name, sep, value = item.partition("=")
        if not sep or not name or not value:
            parser.error(f"--consume-dir-for expects NAME=PATH, got {item!r}")
        consume_for[name] = value
    legacy = args.legacy_root
    if legacy is None and args.render_project:
        legacy = str(Path(args.compose_dir) / "consume")
    try:
        for project in args.render_project:
            candidates.append(render_consume_source(
                args.compose_dir, project, files=args.compose_file,
                env_file=args.env_file,
                consume_dir=consume_for.get(project)))
        for raw in candidates:
            if str(raw).strip():
                print(f"canonical: {canonicalize(raw, args.base)}")
        errors = validate(candidates, legacy_root=legacy, base=args.base)
    except (RuntimeError, subprocess.SubprocessError, OSError, ValueError,
            KeyError, TypeError, AttributeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 2
    print(f"consume paths OK: {len(candidates)} distinct")
    return 0


if __name__ == "__main__":
    sys.exit(main())
