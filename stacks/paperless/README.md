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
the per-deployment consume directory are consumed from the bind mount;
their originals land in the `media` volume. The consume path defaults to
`./consume/<compose-project>` (STAB-FU #233) so two projects in this
directory never share it; institutional deployments set an explicit,
distinct `PAPERLESS_CONSUME_DIR` and start through the supported
entry point `python3 stacks/paperless/up.py -p <project>` (add
`--consume-dir PATH` and `--also PATH` per already-running deployment).
It renders the consume source and refuses duplicates (incl. symlink
aliases), nested ancestor/descendant paths, and the legacy bare
`consume/` root before compose runs. Render and startup share one
compose command/env construction (ambient `PAPERLESS_CONSUME_DIR` is
stripped, `--consume-dir` is passed through), so the validated path
is the launched path; trailing arguments must start with `up`.
Startup is serialized by a per-checkout file lock held through the
whole `compose up` run (wait bound 1200 s, above the 180 s render +
900 s up timeouts). Limits: `--also` must enumerate every
already-running deployment (omitting one passes unchecked), two
checkouts of this stack do not contend on the same lock, relative
`--also` paths resolve against the stack directory, and
canonicalization does not detect case-only aliases on
case-insensitive filesystems or bind-mount aliases. The
standalone `check_consume_paths.py --render-project ...` form remains
for manual multi-project preflight. Trust boundary: an unrestricted
shell/root operator can bypass these entry points with raw
`docker compose`; the guarantee covers deployments launched through
the supported path. OCR baseline: Tesseract, `ita+eng`,
`PAPERLESS_OCR_MODE=auto` (valid Paperless 3.5.1 values are
`auto`, `force`, `redo`, `off`; `auto` runs OCRmyPDF with
`--skip-text` - `skip` is not a valid value and triggers runtime
warning W003).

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
| default (personal) | `compose.yaml` | none set | default bridge network; loopback-only publish, egress open by default - restrict egress via host firewall policy (see Egress model) |
| profile-a | `+ compose.profile-a.yaml` | webserver 3072m + db 1024m + broker 256m = **4352m (~4.25 GiB)**; cpus 4.0+1.0+0.5=5.5 | same as base (limits only) |
| offline (institutional / WF-11) | `+ compose.offline.yaml` | none set | **mandatory for WF-11 deployments:** default network `internal: true`, no NAT egress; fail-closed at config/runtime/network level (no egress, and on Compose 2.26 the published host port does not materialise - access via `docker exec` only) |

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

**Explicit amendment of #87 acceptance (runtime evidence, smoke run
b3fe0edc):** #87 originally required restricted egress by default via
`internal: true` in the base network. Runtime evidence disproves that
combination on Compose 2.26.1-4: `internal: true` plus a published port
never binds (host curl returned `000` while curl inside the webserver
returned `200`). The base `compose.yaml` therefore no longer sets
internal networks; services run on the default bridge and the
webserver is published on loopback only.

- **Personal profile (base):** loopback ingress only; egress is open
  by default and must be restricted by host firewall policy if
  required. The Compose network alone is not a security boundary.
- **Institutional / WF-11 profile:** `compose.offline.yaml` is
  mandatory. It sets the default network `internal: true` (no NAT
  egress, no cloud OCR, no update check on the processing path) and
  fails closed at config/runtime/network level: services cannot
  reach the outside, and on Compose 2.26 the published host port
  does not materialise either (see the warning header in that file;
  smoke access is via `docker exec` curl to 127.0.0.1:8000 inside
  the webserver). A host firewall policy is still required for a
  hard deny beyond Compose; do not present the Compose network
  alone as a security boundary.

## Email ingestion (opt-in override)

`.eml` ingestion needs Tika + Gotenberg, which the base stack does not
provide (without them the email parser fails with `Connection refused`,
#95). Add the override explicitly:

```bash
docker compose -f compose.yaml -f compose.profile-a.yaml -f compose.email.yaml up -d
```

`tika` (1024m) and `gotenberg` (512m) publish no ports; the webserver
gets `PAPERLESS_TIKA_ENABLED=1`, `PAPERLESS_TIKA_ENDPOINT` and
`PAPERLESS_TIKA_GOTENBERG_ENDPOINT`. Budget: profile-a sum 4352m +
1536m = **5888m (~5.75 GiB)**, leaving only ~256MiB of the 6 GiB cap - this
does **not** fit the previous ~1.75 GB headroom claim; raise the WSL2
cap explicitly if you run email under Profile A. Measured 2026-12-11:
30/30 synthetic `.eml` fixtures consumed with content and archive PDFs,
originals byte-identical 30/30 (`benchmarks/email-evidence.md`);
attachment *text* is not extracted into content. Mail-rule (IMAP)
ingestion/retention was measured 2026-12-11 with a disposable
GreenMail (`compose.mailtest.yaml`, test-only): attachments-only rule
with mark-read action consumed the synthetic attachment,
stored original byte-identical, server message retained same UID
byte-identical and marked read, no duplicate on re-trigger
(`benchmarks/mail-rule-imap-evidence.md`). **NOT RUN:** real-world
`.eml` variety, live mailbox providers, destructive rule actions.

## Backup / restore

Not in this ticket: the full backup/restore runbook is ticket #92. This
stack's state to back up later is the `data`, `media`, `export` and
`db-data` volumes plus the per-deployment consume directory (`consume/<project>/`
or `PAPERLESS_CONSUME_DIR`); exporter/importer behaviour is
documented in the WF-02 baseline and verified in #92, not here.

**Importer boundary warning (#93 test 6, measured):**
`document_importer` pointed at a *non-empty foreign* deployment
partially overwrites existing DB rows before crashing
(`FileExistsError`, DB/media divergence). The importer is an
operator shell tool, **not** a boundary control: run it only into a
fresh/empty target (or the same deployment for disaster recovery),
and rely on deployment separation (credentials, DB, volumes,
network) for isolation. Evidence: `benchmarks/isolation-evidence.md`
test 6; round-trip into fresh deployments verified in
`benchmarks/backup-restore-evidence.md`.

**Restore pre-flight guard (#92 residual):** always run
`restore_guard.py` in this directory before `document_importer`, or use the
supported automated entry point `guarded_restore.sh` (STAB-04, #204), which
runs the same check and only then invokes the importer:

```bash
# after document_exporter, stamp the set with its owning deployment id
python3 stacks/paperless/restore_guard.py stamp \
  --export-dir <export-dir> --deployment-id <owning-deployment-id>
# before importing, check the target (observed count is mandatory)
python3 stacks/paperless/restore_guard.py check \
  --export-dir <export-dir> --target-deployment-id <target-deployment-id> \
  --target-doc-count <observed-count-in-target>
```

Exit 0 ALLOW only for same-deployment into an empty target; exit 2
missing/ambiguous metadata, 3 cross-deployment, 4 non-empty target
all REFUSE before the importer runs. Exit 5 REFUSE `restamp_refused`
when `stamp` would change the deployment_id of an existing sidecar
without `--force-restamp` (same-id re-stamp is allowed and refreshes
the hash). Exit 6 REFUSE `hash_mismatch` when the backup set changed
after stamping. The sidecar (`.deployment-id`) carries the
deployment id plus `sha256:<hash>`, a SHA-256 over the sorted
relative-path + per-file-SHA-256 list of every file in the export
dir (sidecar excluded); `check` recomputes it, so a file added or
modified after stamp is refused. The deployment id is an
operator-managed label (not a secret): a clean rebuild of the same
deployment is provisioned with the same id. Bypassing the guard and
running the importer directly remains possible with shell access, so
the guard is a control on the documented restore path, not a
security boundary against a shell operator (operator decision,
recorded on PR #165 / issue #92), and not a replacement for
deployment separation. Measured drill: `benchmarks/backup-restore-evidence.md`
(second residuals run, 2026-12-11).

The offline profile also sets `PAPERLESS_ENABLE_UPDATE_CHECK=false`
(`compose.offline.yaml`): the 3.5.1 UI-settings view then reports
`update_checking.backend_setting=false`, which migrates the frontend
update-checking setting to disabled (no GitHub API ping from the
browser, nothing on the processing path).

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
