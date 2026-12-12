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
  Requires a non-empty project identity (no `/`, `.`, `..`), renders
  and validates this deployment's path plus `--also` paths of
  deployments already running, all under an flock
  (`.consume-preflight.lock`, 30 s timeout, fail-closed), then runs
  compose. Any validation/render error exits 2 and compose never runs.
- Trust boundary documented in README and `up.py`: unrestricted
  shell/root operators can bypass supported entry points with raw
  `docker compose`; guarantees cover the supported path.

## Evidence

`tests/paperless/test_consume_isolation.py` - 19 tests OK:

- Exact duplicates, symlink aliases, legacy root, empty/root (from
  #233), plus nested both directions, symlink-parent nested alias,
  distinct siblings pass, CLI nested rc=2.
- Render mode: alpha+beta disjoint rc=0; explicit nested
  (`<tmp>/a` vs `<tmp>/a/b`) rc=2 with `nested` reason.
- Entry point: missing/invalid project rc=2; `--also` equal to the
  rendered default path refused as duplicate before compose runs.

Full `tests/paperless` suite and CI: recorded in the implementing PR.

## NOT RUN / residual

- Simultaneous-start race beyond lock serialization of the supported
  entry point: NOT RUN against two live deployments (lock unit
  behavior only; raw compose bypass remains possible by design).
- Legacy `consume/` migration: still none (files preserved, manual
  operator move only), unchanged from #233.
