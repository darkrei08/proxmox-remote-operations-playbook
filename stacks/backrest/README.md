# Backrest stack (prepared, NOT DEPLOYED)

Purpose: optional web UI/orchestrator in front of restic, per upstream
[garethgeorge/backrest](https://github.com/garethgeorge/backrest). This
directory is a prepared compose file only. Production deployment needs a
separate approval and, per OPS-05, an independent destination decided
first; see
[backup-recovery-preparation.md](../../docs/proxmox/backup-recovery-preparation.md).

## Upstream facts (verified 2026-12-10)

- License: GPL-3.0 (upstream `LICENSE` file / repo license metadata).
- Image: `ghcr.io/garethgeorge/backrest` (also Docker Hub
  `garethgeorge/backrest`). Pinned here by tag and digest:
  `v1.15.0@sha256:1622d039cb77c35146409b6e3aa5f0455d7055eaeb24f35db8b1b8af4368c1db`
  (multi-arch OCI index digest, resolved at preparation time).
- Docker socket: **not needed** for plain file backups. Upstream mounts
  `/var/run/docker.sock` only for the optional Docker lifecycle hooks and
  Docker-backup discovery features. This compose mounts no socket and no
  host root filesystem.
- Auth: first-run web setup prompts for username/password creation
  (upstream README). The UI is published on loopback only here
  (`127.0.0.1:9898`); do not widen that without a separate review.
- Health: upstream serves unauthenticated `GET /readyz` (and `/healthz`)
  readiness/liveness handlers; the Alpine-based image ships `curl`, so the
  compose healthcheck uses `curl -fsS http://127.0.0.1:9898/readyz`.

## What to fill in .env

Copy `.env.example` to `.env` and fill it locally (`.env` is git-ignored):

- `TZ` - timezone name, e.g. the operator's local zone.
- `RESTIC_PASSWORD_FILE` - pointer to a secret file only if a separately
  approved deployment mounts one; Backrest normally stores per-repo
  passwords/commands in its own config via the UI. Do not put a real
  password value in `.env` beside this repo without that approval.

## Data, config, and backup warning

- State lives in two named volumes: `backrest-data` (`BACKREST_DATA=/data`)
  and `backrest-config` (`BACKREST_CONFIG=/config/config.json`).
- **The Backrest config is itself critical**: it holds repo definitions and
  password commands/references. Back up both volumes (or export the config)
  to the independent destination once OPS-05 decides it, and test restoring
  them. Losing the config volume can mean losing repo access paths even if
  the restic repositories survive.
- No host backup paths or repository mounts are defined here on purpose:
  source paths and the repository location are part of the gated production
  design, not this preparation.

## Validation

`docker compose config` (config render only, never started) was run at
preparation time if Docker was available; see the preparation document for
the exact outcome recorded then. Re-run before any approved deployment.
