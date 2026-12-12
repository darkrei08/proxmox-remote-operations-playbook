# STAB-FU2 #235 - consume hardening evidence

Date: 2026-12-12. Follow-up to #233 (PR #234, merge 5f58de9).
Residuals from the #234 reviewLoop verdict, re-prioritized by the
operator: nested-path overlap = P0, manual preflight = P1 (APT gate).

## Change

- `check_consume_paths.validate()`: pairwise ancestor/descendant
  rejection on canonical (symlink-resolved) paths, both directions.
  Distinct siblings still pass; segment-aware (`consume` vs
  `consume2` is not nested).
- `check_consume_paths.py --render-project NAME`: renders each
  project's consume source via `docker compose config --format json`
  (per-project `--consume-dir-for NAME=PATH` override, render failure
  is fail-closed exit 2) and validates the rendered set, legacy bare
  `consume/` root included.
- `stacks/paperless/up.py`: supported deployment entry point.
  Requires a non-empty project identity (no `/`, `.`, `..`) and
  trailing args starting with `up`, renders and validates this
  deployment's path plus `--also` paths of deployments already
  running (relative `--also` resolves against the stack dir), all
  under an flock (`.consume-preflight.lock`, held through the whole
  `compose up` run, 1200 s wait bound above the 180 s render +
  900 s up timeouts, fail-closed), then runs compose with the same
  cmd/env construction as the render (`compose_command`/`compose_env`
  in `check_consume_paths.py`): ambient `PAPERLESS_CONSUME_DIR` is
  stripped and `--consume-dir` reaches the launched container, so
  the validated path is the launched path. Malformed render output
  is converted to a render error; any pre-start validation/render
  error exits 2 before compose is invoked (a `compose up` timeout
  exits 2 after compose may already have partially started).
- Trust boundary documented in README and `up.py`: unrestricted
  shell/root operators can bypass supported entry points with raw
  `docker compose`; guarantees cover the supported path.

## Evidence

`tests/paperless/test_consume_isolation.py` - 25 tests (19 from the
initial #235 change plus review-fix tests):

- Exact duplicates, symlink aliases, legacy root, empty/root (from
  #233), plus nested both directions, symlink-parent nested alias,
  distinct siblings pass, CLI nested rc=2.
- Render mode: alpha+beta disjoint rc=0; explicit nested
  (`<tmp>/a` vs `<tmp>/a/b`) rc=2 with `nested` reason.
- Entry point: missing/invalid project rc=2; `--also` equal to the
  rendered default path refused as duplicate before compose runs.
- Review fixes (fake-docker argv/env capture): explicit
  `--consume-dir` reaches the launched `compose up` env; ambient
  `PAPERLESS_CONSUME_DIR` is stripped from both invocations;
  malformed render (`{}`) exits 2 without traceback and compose up
  is never invoked; non-`up` trailing args refused before any
  docker call; relative `--also` resolves against STACK; lock
  timeout fails closed and re-acquires after release.

Full `tests/paperless` suite after the review fixes: 142 tests OK,
skipped=2 (`python3 -m unittest discover -s tests/paperless
-p 'test_*.py'`). CI on the implementing PR: recorded in the PR.

## NOT RUN / residual

- Simultaneous-start race beyond lock serialization of the supported
  entry point: NOT RUN against two live deployments (lock contention
  unit-tested; raw compose bypass remains possible by design).
  Serialization is per-checkout only, and `--also` completeness is
  the operator's duty: an omitted already-running deployment is not
  checked. Case-only aliases on case-insensitive filesystems and
  bind-mount aliases are not detected by canonicalization.
- Legacy `consume/` migration: still none (files preserved, manual
  operator move only), unchanged from #233.
