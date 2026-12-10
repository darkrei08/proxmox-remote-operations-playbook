# Paperless stack (V0-1 scaffold, prepared, NOT RUN)

Version-pinned Paperless-ngx **v3.5.1** deployment scaffold for issue #87
(V0-1 in `docs/document-intelligence/roadmap-and-implementation-plan.md`):
PostgreSQL + Redis broker, Docker Compose only, no extra services. This
change creates files and validates config rendering; **the stack was not
booted, no image was pulled, and no container was started here** (see
Validation). Deployment, first login and consumption are later steps.

## Quickstart

From this directory:

```bash
cp .env.example .env   # then fill real secrets locally; .env is git-ignored
docker compose up -d
# Profile A (6 GB WSL2 cap):
docker compose -f compose.yaml -f compose.profile-a.yaml up -d
# Offline / restricted egress:
docker compose -f compose.yaml -f compose.offline.yaml up -d
```

The UI is published on loopback only: `http://localhost:${PAPERLESS_PORT:-8000}`
(set `PAPERLESS_URL` to match if the port changes). Documents dropped in
`./consume/` are consumed from the bind mount; their originals land in the
`media` volume. OCR baseline: Tesseract, `ita+eng`, `PAPERLESS_OCR_MODE=skip`.

## Digest pinning

All three images are pinned by tag **and** digest in `compose.yaml`
(verified from the registries on 2026-12-10, issue #87):

| Image | Digest |
|---|---|
| `ghcr.io/paperless-ngx/paperless-ngx:3.5.1` | `sha256:8508853b8a0f8394074260957d0be186c8c64f346973b24a7583de4580f306b9` |
| `postgres:16-alpine` | `sha256:a0aa83bb6b608d6d3471e79745b6be0fd25f09d1ae6a2ad87bb4b0074816ffbf` |
| `redis:7-alpine` | `sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe` |

To re-pin after an intentional version bump, pull the new tag, read
`{{index .RepoDigests 0}}` via `docker image inspect`, rewrite each
`image:` as `<name>:<tag>@sha256:<digest>`, and update this table in the
same commit. Never use `latest`.

## Profiles

| Profile | File(s) | Memory limits (sum) | Egress |
|---|---|---|---|
| default | `compose.yaml` | none set | **default network `internal: true`, no NAT egress (restricted by default)** |
| profile-a | `+ compose.profile-a.yaml` | webserver 3072m + db 1024m + broker 256m = **4352m (~4.25 GiB)**; cpus 4.0+1.0+0.5=5.5 | restricted by default (base) |
| offline | `+ compose.offline.yaml` | none set | explicit restatement of the default internal network |

Profile A justification (WF-12/WF-06 in `inference-selection.md` and
`hardware-profiles.md`): one OCR worker is about 1.5-2 GB and PostgreSQL
1-1.5 GB inside the 6 GB WSL2 cap, with the fit depending on a
one-heavy-worker-at-a-time schedule. The webserver limit (3072m) covers
Django plus that single consumer/OCR worker; db (1024m) stays at the low
end of its WF-12 range because this stack has no pgvector; broker (256m)
is queue only. The sum leaves ~1.75 GB of the cap for WSL2/Docker
overhead. These limits are guardrails: one heavy OCR worker at a time is
enforced by Paperless consumer settings, and the OCR peak remains
unmeasured until V0-8 (WF-06).

## Egress model and its limits

The base `compose.yaml` already makes the default network internal:
services can reach each other but get no NAT egress, which enforces the
WF-11 offline invariant at Compose level by default (no cloud OCR, no
update check on the processing path); `compose.offline.yaml` restates
the same network explicitly for clarity. Honest limit: this is not a
host firewall. A hard deny still requires host-level firewall policy;
do not present the Compose network alone as a security boundary.

## Backup / restore

Not in this ticket: the full backup/restore runbook is ticket #92. This
stack's state to back up later is the `data`, `media`, `export` and
`db-data` volumes plus `consume/`; exporter/importer behaviour is
documented in the WF-02 baseline and verified in #92, not here.

## Validation

Run from the repository root, config rendering only (never starts
containers):

```bash
python3 -c "import yaml,glob; [yaml.safe_load(open(f)) for f in glob.glob('stacks/paperless/*.yaml')]"
docker compose --env-file stacks/paperless/.env.example -f stacks/paperless/compose.yaml config
docker compose --env-file stacks/paperless/.env.example -f stacks/paperless/compose.yaml -f stacks/paperless/compose.profile-a.yaml -f stacks/paperless/compose.offline.yaml config
```

**NOT RUN:** no container started and no image pulled in this change;
the commands above only parse YAML and render the merged config. Record
their actual exit codes in the change report, not assumed PASS lines.
