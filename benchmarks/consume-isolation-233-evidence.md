# STAB-FU #233 - Paperless consume isolation evidence

Date: 2026-12-12. Branch `fix/consume-isolation` from `origin/dev` (e1f2826).

## Root cause (before)

`stacks/paperless/compose.yaml` mounted `./consume:/usr/src/paperless/consume`.
Compose project names scope named volumes, not relative bind mounts:
projects `alpha` and `beta` rendered from the same directory resolved
the identical host source `stacks/paperless/consume` (pre-fix render
recorded in the STAB-FU baseline analysis; literal bind on origin/dev).

## Fix

- `compose.yaml`: consume source is now
  `${PAPERLESS_CONSUME_DIR:-./consume/${COMPOSE_PROJECT_NAME:-paperless}}`.
  Generic installs derive `consume/<project>` per deployment;
  institutional deployments set an explicit `PAPERLESS_CONSUME_DIR`.
  Bare `./consume` is never the default (no silent shared fallback).
- `stacks/paperless/check_consume_paths.py`: preflight entry point.
  Canonicalizes paths (symlinks resolved) and refuses empty paths,
  `/`, exact duplicates incl. symlink aliases, and the legacy shared
  `consume/` root with `--legacy-root`. Exit 2 with reasons.
- `.env.example`: `PAPERLESS_CONSUME_DIR` documented, unset by default.
- Legacy files in an existing bare `consume/` are untouched: no code
  migrates, moves, or deletes them. Operators move files manually if
  they adopt the new per-project directory.

## Static/render evidence

`tests/paperless/test_consume_isolation.py` - 10 tests OK:

- alpha/beta renders from the same directory are disjoint
  (`consume/alpha` vs `consume/beta`), neither equals bare `consume/`.
- Explicit identical `PAPERLESS_CONSUME_DIR` renders equal for both
  projects and the preflight CLI rejects the pair (exit 2).
- Symlink alias of one directory is rejected as duplicate.
- Override combinations render rc=0 with project-scoped consume:
  base, +profile-a, +email, +offline, +offline-usable,
  +offline-usable+email+apt-pipeline+apt-full (dummy LLM key).
- `benchmarks/verify_ingestion_hashes_89.py` static checks 12/12 PASS
  (assertion updated to the per-deployment bind).

Rendered evidence uses only `.env.example` placeholders; no secret
values are printed.

## Disposable runtime evidence (T3)

Two disposable projects from the same stack directory, explicit
temporary consume dirs (`/tmp/stabfu-alpha/consume`,
`/tmp/stabfu-beta/consume`), ports 18096/18097, distinct credentials:

- Placed `doc-alpha.txt` (sha256 prefix `850a1b5d2d61`, marker
  `ALPHA-STABFU-UNIQUE-7f3a`) in alpha's host consume dir and
  `doc-beta.txt` (prefix `3a21447725d5`, marker
  `BETA-STABFU-UNIQUE-91bc`) in beta's.
- API after ingestion: alpha count=1 title `doc-alpha`, own marker in
  content=true, beta marker=false; beta symmetric (count=1,
  `doc-beta`, own=true, other=false). Host consume dirs empty after
  ingestion (files consumed by each deployment's own consumer).
- Both webservers restarted; counts and titles persisted.
- Note: the first poll used a freshly created user without document
  permissions and saw HTTP 403 (masked as empty); the disposable
  users were promoted to superuser and the checks above re-read.
  Evidence identity is title + content marker + placed-file hash;
  the list payload's checksum field was null.

Teardown: `compose down -v` for both projects, temporary dirs and env
files removed, no `alpha`/`beta` containers or volumes remain.

## NOT RUN / residual

- Live migration of a pre-existing bare `consume/` directory: NOT RUN
  (by design no automatic migration; manual operator move only).
- Institutional absolute-path deployments on a production host:
  NOT RUN (only disposable `/tmp` paths exercised live).
- #205 firewall frontier and #93 verdict: unchanged by this ticket;
  see `benchmarks/205-closure-options.md`.
