# #92 backup/restore verification + offline-egress run (disposable stacks)

Date: 2026-12-10 (Europe/Rome). Coherent run window: 21:10:12-21:14:56+01:00.
Figure class: **measured this run** for every figure below.

Method: three disposable Compose stacks copied from `stacks/paperless/`
into a temp dir (`.env` with generated secrets per stack, never printed),
digest-pinned Paperless-ngx 3.5.1 / postgres:16-alpine / redis:7-alpine
(cached on this host), profile-a limits on all three. Because
`compose.yaml` fixes `container_name: paperless-*`, the stacks cannot
coexist: they ran **sequentially** (A backed up and torn down, then B,
then offline). Fixtures are synthetic only: the two born-digital txt
fixtures of #89 plus `benchmarks/corpus/scanned/scan-it-clean-4.png`
(already present, not regenerated).

Note on a discarded first attempt (same hour, not used for the figures
below): the exporter failed with `CommandError: That path doesn't exist`
because the export target directory must exist first, and the offline
API probe via `127.0.0.1` returned HTTP 400 (see DisallowedHost note
below). Both were fixed (`mkdir -p` before export; `localhost` Host
inside the container) and the run above repeated as one coherent pass.
No security setting was weakened in either attempt.

## Stack A (project `paperless-src`, port 18081) - measured this run

Boot: login page HTTP 200 via `localhost` (poll 9); `createsuperuser`
exit 0; token API HTTP 200. The 3 fixtures were dropped into `consume/`;
the API reached 3/3 documents with non-empty content at the 20 s poll.

| original_file_name | title | versions[0].checksum (prefix) | content_len |
|---|---|---|---|
| scan-it-clean-4.png | scan-it-clean-4 | `0c00a2b3ced3eb20...` | 337 |
| smoke-born_digital-en-1.txt | smoke-born_digital-en-1 | `8d9d022d38ccb310...` | 463 |
| smoke-born_digital-it-1.txt | smoke-born_digital-it-1 | `cb772e7baad61e47...` | 402 |

Host SHA-256 of the fixtures before ingest matched the API checksums
(all 64 hex chars; prefixes above).

## Backup set from A - measured this run

Exporter/importer CLI (3.5.1 `--help`, checked before use): both take a
single positional path (`document_exporter <target>`,
`document_importer <source>`). Neither exposes a `--no-clobber` or merge
flag; relevant options are `--data-only`, `--passphrase`, `--batch-size`
(importer) and filename/archive/thumbnail/zip options (exporter). The
export target directory must already exist (first-attempt failure above).

| Artifact | Size (bytes) | SHA-256 (prefix) | Notes |
|---|---|---|---|
| Native export (`document_exporter`) | 9 files copied out | manifest `94965d3ba0141601b8533b62899a1571d98a2e4cf161d191513536f3539bf3d9` | 3 originals + 1 archive PDF + 3 thumbnails + `manifest.json` (50,606 B) + `metadata.json`; exporter exit 0 |
| `media.tgz` (volume tar via `exec tar`) | 75,712 | `c78fce3ee3b6b6c081...` | 13 entries (originals, archive, thumbnails, lock) |
| `data.tgz` (volume tar via `exec tar`) | 14,299 | `8f2f8dd929015b9f...` | 35 entries |
| `db.sql` (`pg_dump` via db container) | 271,572 | `b258a77c4bc922f5...` | plain SQL dump, exit 0 |

All artifacts lived only in the temp dir and were deleted at cleanup;
hashes above are the recorded provenance, not retained dumps.

## Stack B restore (project `paperless-dst`, port 18082, fresh volumes, different secret) - measured this run

Boot: login HTTP 200 (poll 10); `createsuperuser` exit 0 (same username
as A, different deployment); initial document count 0. The export was
copied into the B webserver and `document_importer <source>` ran with
exit 0, printing the expected `Found existing user(s), this might
indicate a non-empty installation` warning (the pre-created superuser)
and proceeding. Result: count 3/3 with content.

| original_file_name | A checksum | B checksum | Verdict | content_len A -> B |
|---|---|---|---|---|
| scan-it-clean-4.png | `0c00a2b3ced3eb20...` | `0c00a2b3ced3eb20...` | MATCH | 337 -> 337 |
| smoke-born_digital-en-1.txt | `8d9d022d38ccb310...` | `8d9d022d38ccb310...` | MATCH | 463 -> 463 |
| smoke-born_digital-it-1.txt | `cb772e7baad61e47...` | `cb772e7baad61e47...` | MATCH | 402 -> 402 |

Spot-check (B, first document by name): `scan-it-clean-4.png` content
begins `scanned fixture 4 language it\n\nregistra totale sezione totale
Fratica allegato @\n...` - the OCR text layer survived the round trip.

### Double-import guard - measured this run, classified honestly

The importer was run a second time against the same export on B.
Actual behaviour: exit 1, **refusal by exception, no duplicates**.
Output warnings first (`Found existing documents(s), this might
indicate a non-empty installation`), then during file copy:

```
FileExistsError: /usr/src/paperless/media/documents/originals/0000001.txt
```

Document count before = 3, after = 3 (checksums and content lengths
unchanged). So the guard holds for counts/no-duplication, but it is not
a clean "already imported" check: the importer starts copying and
crashes on the first colliding original. 3.5.1 has no `--no-clobber`
flag to request a gentler refusal (see CLI note above).

## Offline run (project `paperless-off`, `internal: true`) - measured this run

Boot with `compose.yaml` + `compose.profile-a.yaml` +
`compose.offline.yaml`: all three services healthy internally
(webserver healthy at poll 13); `docker compose ps` shows **no
published port** for the webserver. Host `curl` to the would-be
loopback port: HTTP 000, curl exit 7 (connection refused) - the known
Compose 2.26 internal-network publish limitation (PR #107, documented
in `stacks/paperless/README.md`), **not weakened**: access was via
`docker compose exec` curl inside the webserver instead.

One refinement of the documented procedure, measured here: inside the
container `http://127.0.0.1:8000/accounts/login/` returns HTTP 400
(DisallowedHost, as in #89, because `PAPERLESS_URL` restricts Host),
while `http://localhost:8000/...` returns HTTP 200. Token and document
API calls therefore used `localhost` as Host via exec-curl; no
`ALLOWED_HOSTS`/security setting was changed.

Ingestion offline behaved as online: 1 txt (`smoke-born_digital-it-1.txt`)
+ 1 scanned PNG (`scan-it-clean-4.png`) via the `consume/` bind mount
reached 2/2 with non-empty content at the 20 s poll, with checksums
matching Stack A's table for the same fixtures (`cb772e7b...` /
`0c00a2b3...`, content_len 402 / 337 - the OCR/content proof of the
offline processing path). A's export `manifest.json` SHA-256
(`94965d3b...6f3539bf3d9`, 50,606 B) was the reference recorded before
A was torn down; the offline documents' checksums verify against it
without any network access.

Egress probe inside the offline webserver: `curl https://example.com`
failed immediately with **curl (6) Could not resolve host:
example.com**, HTTP 000, exit 6 - DNS-class failure on the internal
network, repeated identically on a second probe. No egress on the
processing path.

## NOT RUN

- Volume-tar restore into B (`media.tgz`/`data.tgz` untarred into a
  fresh stack): NOT RUN - the native importer path was used, per
  ticket order. The tars were produced and hashed only.
- `pg_dump` restore into B: NOT RUN (same reason).
- Encrypted (`--passphrase`) or zip (`-z`) export/import variants:
  NOT RUN.
- Cross-deployment refusal beyond the double-import on B (e.g.
  importing the same export into a third deployment, or into a
  non-empty production-like instance): NOT RUN.
- Hard host-firewall egress deny beyond the Compose `internal: true`
  network: NOT RUN (Compose network alone is not presented as a
  security boundary, per `stacks/paperless/README.md`).

## Acceptance map (#92) - honest status

Run provenance: implementation run `659034b4`, independent review
`32fe485c` (read-only; stacks already destroyed).

| Acceptance item | Status |
|---|---|
| Restore reproduces documents + document hashes | **PROVEN** (B count 3/3, checksum + content_len MATCH per doc) |
| Restore reproduces exported `manifest.json` | **NOT PROVEN** - B was never re-exported; document checksums were compared, the manifest artifact itself was not reproduced or hash-compared -> **SUPERSEDED 2026-12-11 (residuals R1): PROVEN content-equal, NOT byte-identical** - B re-exported, 226/226 entries, only 3 `fields.modified` timestamps differ (see Residuals run) |
| Offline pipeline (ingest + OCR with egress disabled) | **PROVEN** for consume-dir ingestion + OCR text (2/2 with content via exec-curl API) |
| Retrieval/search explicitly exercised | **PARTIAL** - documents were fetched by count/content via the API; the search endpoint was not exercised -> **SUPERSEDED 2026-12-11 (residuals R2): PROVEN for simple-term search** - `search=` returned the content-word hits, nonsense control returned 0; `query=` returned 0 for the same terms |
| Update check never on processing path | **NOT VERIFIED** - no update-check behaviour was observed or tested in either run -> **SUPERSEDED 2026-12-11 (residuals R3): BOUNDED EVIDENCE** - a mechanism exists in code (`ENABLE_UPDATE_CHECK` / `PAPERLESS_ENABLE_UPDATE_CHECK`, default `"default"`, surfaced by the UI-settings view), it was not set in this stack's env, no consumer/task reference and no update-check log line was found by the bounded probes; front-end-initiated checking was NOT RUN, so absence beyond the probes is not claimed |
| Per-deployment backup sets | **NOT PROVEN beyond one set** - one backup set from A was produced and restored into B (different secret); no second deployment's set or set-isolation proof was attempted -> **SUPERSEDED 2026-12-11 (residuals R4): PROVEN** - B's own export (B1) was restored into fresh deployment C (different secret), 3/3 checksums+counts MATCH |
| Cross-deployment restore refused | **NOT SATISFIED beyond double-import** - A->B restore succeeded by design (native importer); only the double-import-into-non-empty-B guard was observed (exit 1 crash-refusal). Refusal toward a third/non-empty deployment: NOT RUN (above) -> **UPDATED 2026-12-11 (residuals R5): status unchanged, framing sharpened** - no HTTP export/import endpoint exists in the OpenAPI schema (93 paths, 0 export/import), so restore is a CLI/shell-authorised operator tool only; per #93 (`benchmarks/isolation-evidence.md` test 6) the importer pointed at a non-empty foreign deployment partially overwrites DB rows before crashing, so it is NOT a boundary control and remains authorised-operator-only. Unauthenticated `GET /api/documents/` still 401 |

Issue #92 therefore remains open only for: the R3 update-check
residual (bounded probes only; frontend NOT RUN) and the
cross-deployment row (NOT SATISFIED as a boundary control - see R5
framing). All other rows are PROVEN or SUPERSEDED-PROVEN above.
-> **SUPERSEDED 2026-12-11 (second residuals run, below):** R3 is
PROVEN at config/backend/frontend-code level with the offline
profile now forcing `PAPERLESS_ENABLE_UPDATE_CHECK=false` (browser
execution still NOT RUN); cross-deployment restore is REFUSED on
the documented guard path (`stacks/paperless/restore_guard.py`,
measured below), while direct importer bypass remains an operator
shell action, not a boundary (owner acceptance recorded
2026-12-11, below).

## Residuals run 2026-12-11

Same method as the run above (sequential disposable stacks, copied
from `stacks/paperless/`, profile-a, digest-pinned 3.5.1, generated
per-stack secrets never printed; stacks cannot coexist because
`compose.yaml` fixes `container_name`, so A -> export -> down -v ->
B -> tests -> down -v -> C, all project names `paperless-r92a/b/c`,
ports 18081/18082/18083 checked free before and after). Host SHA-256
of the 3 fixtures before ingest matched the #92 run
(`8d9d022d...` en txt, `cb772e7b...` it txt, `0c00a2b3...` scanned
png). A reached 3/3 with content at poll 7; A export exit 0, 9
files; B import (fresh volumes, different secret) exit 0, 3/3 with
checksums+content_len MATCH vs A (same table as #92 run); C import
of B's own set exit 0, 3/3 MATCH (R4).

### R1 Manifest reproduction

| Expected | Actual | Verdict |
|---|---|---|
| B re-export `manifest.json` byte-identical to A's | A sha256 `f8eb8e794c4c93744ccb31adfb594eaafaf436816e8afdb8397389232fa84db9` (50,606 B) vs B sha256 `55ff7f9cf6f7ef465d807769fc3a110fbe8bef17b1cb2dd45f7a75868bd6add3` (50,606 B): hashes differ; raw `diff` output = 12 lines total of which 3 are changed content lines (raw diff not retained verbatim; the parsed entry comparison below is the retained evidence), 3 changed lines, all `fields.modified` timestamps on the 3 `documents.document` entries (pk 1/2/3). Parsed comparison: 226 vs 226 entries, 223 identical; the 3 differing entries differ ONLY in `modified` (equal ignoring that field: True). Title/checksum/filename/archive fields all equal. The other 8 exported files (originals, archive PDF, thumbnails, `metadata.json`) are byte-identical A vs B. | **content-equal-with-diff-lines** (not byte-identical) |

### R2 Search endpoint (on B, authenticated)

| Probe | Expected | Actual (all HTTP 200) | Verdict |
|---|---|---|---|
| `GET /api/documents/?page_size=100&search=municipality` (content-only word of the en doc) | 1 hit, en doc | count=1, hits=[(3, `smoke-born_digital-en-1`)] | PASS |
| `...&search=Fratica` (OCR content word of the scanned doc) | 1 hit, scanned doc | count=1, hits=[(1, `scan-it-clean-4`)] | PASS |
| `...&query=municipality` / `...&query=Fratica` | hit if `query=` were the term parameter | count=0, no hits (schema lists both `search` and `query` params on `GET /api/documents/`; empirically `search=` is the working simple-term parameter in this run) | `query=` NOT the simple-term param |
| `...&search=zzqqxxyynonsense42` (nonsense control) and `...&query=zzqqxxyynonsense42` | 0 hits | count=0 both | PASS (control) |

### R3 Update-check (bounded evidence only)

Probes run on B / in the pinned image; NOT RUN: loading the web UI
or exercising any front-end-initiated check.

| Probe | Actual | Verdict |
|---|---|---|
| `docker logs paperless-webserver --tail 1000 \| grep -ci update` and variants | `update` count 5, all unrelated (migration `auth.0011_update_proxy_permissions`, task names `process_cf_select_update`, `bulk_update_documents`, `update_document_content_maybe_archive_file`, `update_document_in_llm_index`); `update.?check\|check.*update` count 0; `version.?check` count 0 | no update-check log line observed |
| `find /usr/src/paperless -maxdepth 4 ( -iname '*update*' -o -iname '*version*check*' )` | no files | no dedicated update-check module/file by name |
| Env names in webserver containing UPDATE/VERSION/CHECK | only `PYTHON_VERSION` (`PAPERLESS_ENABLE_UPDATE_CHECK` not set in this stack) | not configured via env here |
| Bounded code grep (`grep -rn 'ENABLE_UPDATE_CHECK\|update_checking\|update.?check' /usr/src/paperless/src`, plus ephemeral `--rm` container re-check on the pinned image) | mechanism EXISTS: `paperless/settings/__init__.py:1071` `ENABLE_UPDATE_CHECK = os.getenv("PAPERLESS_ENABLE_UPDATE_CHECK", "default")`; only other references are `documents/views.py` `UiSettingsView` (surfaces it as `update_checking.backend_setting`) and `documents/serialisers.py` (strips it on save). No consumer/ingestion-task reference found by these probes. | **BOUNDED**: backend exposes the setting to the UI; ingestion path did not touch it in any probe; absence beyond these probes / front-end behaviour NOT VERIFIED |

### R4 Per-deployment backup sets

| Expected | Actual | Verdict |
|---|---|---|
| B's own export (B1, produced after the A->B restore, R1 export) hash differs from A1 | manifest hashes differ (R1: `f8eb8e79...` vs `55ff7f9c...`, timestamps only); other 8 files byte-identical | sets are distinct artifacts |
| B1 independently restorable into fresh C (different secret) | C (`paperless-r92c`, port 18083) importer exit 0; count 3/3, checksums `0c00a2b3...`/`8d9d022d...`/`cb772e7b...` and content_len 337/463/402 MATCH A and B | **PROVEN** - per-deployment set restorability |

### R5 Restore authorisation surface (on B)

| Probe | Actual | Verdict |
|---|---|---|
| `GET /api/schema/` (authenticated) | HTTP 200, 340,175 B OpenAPI; 93 paths; paths containing `export`/`import`: none; operations mentioning export/import: none. (`GET /api/` and `/api/docs/` returned 302 with empty body in this run - index not obtained; schema used instead.) | no HTTP export/import endpoint in the API surface |
| Authenticated `GET /api/documents/export/` and `/api/documents/import/` | HTTP 404 both | no such routes |
| Unauthenticated `GET /api/documents/` | HTTP 401 | auth still required |
| CLI exporter/importer | only path exercised in this and the #92 run | restore = shell-authorised operator tool (CLI-only). Per #93 test 6 (`benchmarks/isolation-evidence.md`): importer into a non-empty foreign deployment partially mutates DB rows before crashing - authorised-operator-only, not a boundary control |

Residuals-run cleanup, measured: `docker compose down -v` rc 0 for
`paperless-r92a`, `paperless-r92b`, `paperless-r92c` (EXIT trap
re-ran all three as a safety net); temp backup sets removed after
recording the hashes above; verified afterwards no `paperless-r92*`
containers/volumes/networks (nor any `paperless-*` leftovers), ports
18081-18083 free (`ss`). Ephemeral `--rm` image container for the
R3 code re-check left nothing. Nothing committed by this run; the
only worktree change is this evidence doc.

## Second residuals run 2026-12-11 (guard + offline update-check)

Same sequential disposable-stack method (projects
`paperless-r92a/b/c`, ports 18081/18082/18083, profile-a, digest-
pinned 3.5.1, generated per-stack secrets never printed, temp dir
removed after). Fixtures (2 this run): `smoke-born_digital-it-1.txt`
(host sha256 `cb772e7baad61e47...`, content_len 402) and
`scan-it-clean-4.png` (`0c00a2b3ced3eb20...`, 337). A reached 2/2
with content (login poll 15); `document_exporter` exit 0 (7 files:
2 originals + archive PDF + 2 thumbnails + `manifest.json` +
`metadata.json`); set stamped `deploy-a` by
`stacks/paperless/restore_guard.py stamp` (exit 0, sidecar
`.deployment-id` inside the export dir carrying the deployment id
plus `sha256:<hash>` over the sorted relative-path + per-file
SHA-256 list, sidecar excluded; the importer ignores it, measured
on C below).

### R3 update-check (offline profile now forces disabled)

`compose.offline.yaml` now sets
`PAPERLESS_ENABLE_UPDATE_CHECK=false` on the webserver. Measured on
offline stack B: `printenv PAPERLESS_ENABLE_UPDATE_CHECK` ->
`false`; authenticated `GET /api/ui_settings/` ->
`settings.update_checking.backend_setting=false`. Frontend bundle
in the pinned image (static inspection, this run): the settings
migration sets `UPDATE_CHECKING_ENABLED` from
`backend_setting != "default"` as `backend_setting.toString() ===
"true"` (so `false`), its default is `false`, and the app calls
`checkForUpdates()` (public GitHub API ping) only behind
`settingsService.get(UPDATE_CHECKING_ENABLED) && ...`. B logs
(`--tail 500`): 0 update-check lines. Egress probe inside B:
`curl https://example.com` -> HTTP 000, curl exit 6 (DNS-class,
internal network). **Browser execution of the UI: NOT RUN** - the
frontend verdict is from the shipped bundle code plus the live
`backend_setting=false`, not from loading the Angular app in a
browser. Nothing on the ingestion/processing path contacts an
update check in any probe (this run + R3 above).

### Cross-deployment restore refused (guard path, measured)

| Probe | Expected | Actual | Verdict |
|---|---|---|---|
| Guard `check` A-set (`deploy-a`) vs fresh offline B as `deploy-b`, observed target count 0 | REFUSE before importer runs | exit 3 `REFUSE cross_deployment backup=deploy-a target=deploy-b`; B count after = 0 (importer never invoked) | **PROVEN refused on documented path** |
| Guard `check` A-set vs fresh C as `deploy-a` (clean rebuild of same deployment), count 0 | ALLOW, then importer reproduces | exit 0 ALLOW; importer exit 0; C count 2/2, checksums + content_len MATCH A (`cb772e7b...`/402, `0c00a2b3...`/337) | **PROVEN** |
| Guard `check` same set vs C after restore, count 2 | REFUSE non-empty | exit 4 `REFUSE target_not_empty count=2` | **PROVEN refused** |
| Guard unit tests (`tests/paperless/test_restore_guard.py`) | allow/refuse matrix incl. missing/ambiguous sidecar, missing count, exit 5 re-stamp refusal and exit 6 hash-mismatch (tampered/added file) | 12 unittest cases PASS, exit 0 (re-run 2026-12-11 on `dev` after PR #165; see below) | **PASS (unit)** |
| Exit 5 (`restamp_refused`) and exit 6 (`hash_mismatch`) on a live stack | refusal before importer runs | NOT RUN on a live stack: proven only by the unit tests above; no live-stack re-stamp or tamper drill was executed in this run | **NOT RUN (live) / PASS (unit)** |

Honest limit unchanged: the guard is a pre-flight on the
documented restore path. An operator with shell access can still
bypass it and run the native importer directly into a non-empty
foreign deployment (#93 test 6 partial-mutation behaviour), so
the importer itself remains NOT a boundary control. #92 closure
on this row still needs the owner reframing/acceptance noted in
R5; what is now proven is refusal *in test* on the documented
path, with zero mutation (count stayed 0 on B).

Owner acceptance recorded 2026-12-11: the #92 owner accepts this
documented-path-only perimeter for AC3. Refusal is proven in test
on the guard path with zero mutation; bypass requires shell
access on the host, which already equals host compromise. The
native importer unguarded partial-mutation behaviour (#93 test 6)
remains a known residual outside this perimeter and is not
claimed as a boundary control.

Cleanup, measured: `docker compose down -v` rc 0 for
`paperless-r92a/b/c` (finally-block re-ran all three); no
`paperless-*` containers left (`docker ps -a --filter
name=paperless-` empty); temp dir removed.

## Cleanup - measured this run

After each stack: `docker compose down -v` for `paperless-src`,
`paperless-dst`, and `paperless-off` (an EXIT trap re-ran all three
downs as a safety net). Verified afterwards: no `paperless-*`
containers, volumes, or networks; temp dir removed; ports
18081/18082/18083 free (`ss`); `git status` shows only this evidence
doc on branch `test/v05-backup-restore`. Nothing committed.

## Browser UI execution addendum 2026-12-11 (#92 last open item)

Closes the single remaining NOT RUN item from the second residuals
run above: **Browser execution of the UI**. Classification labels:
**LIVE RUN** = executed against a disposable stack / real browser in
this run; **STATIC/RERUNNABLE** = deterministic check that needs no
stack (rerun via `tests/paperless/test_browser_ui_offline.py`).

### LIVE RUN - disposable offline stack + headless Chromium

Method: named project `paperless-r92ui`, files `compose.yaml` +
`compose.profile-a.yaml` + `compose.offline.yaml` (digest-pinned
Paperless-ngx 3.5.1, profile-A limits), synthetic data only (one
synthetic superuser, no documents ingested), generated secrets in a
temp env file never printed, teardown `down -v` in an EXIT trap.
Three preceding attempts failed at harness level only (inside-poll
HTTP 400 from the `Host` mismatch against `PAPERLESS_URL`, a CDP
script regex syntax error, a login-field selector miss); no verdict
was taken from them. The run below is the evidence run.

| Probe | Command / path | Exit | Actual | Verdict |
|---|---|---|---|---|
| Render offline config | `docker compose -p paperless-r92ui --env-file <temp> -f compose.yaml -f compose.profile-a.yaml -f compose.offline.yaml config` | 0 | rendered `PAPERLESS_ENABLE_UPDATE_CHECK: "false"`, `internal: true`, profile-A `mem_limit` 3221225472 / 1073741824 / 268435456, `cpus` 4 / 1 / 0.5 | PASS |
| Boot stack | same compose `up -d` | 0 | webserver/db/broker up (healthy) | PASS |
| Login page inside webserver | `docker exec paperless-webserver curl -H 'Host: paperless.local' http://127.0.0.1:8000/accounts/login/` poll | 0 at poll 16 | HTTP 200 (polls before app-ready: 000) | PASS |
| Create synthetic superuser | `python manage.py createsuperuser --noinput` (creds via exec env, never printed) | 0 | `Superuser created successfully.` | PASS |
| Flag in webserver env | `docker exec paperless-webserver printenv PAPERLESS_ENABLE_UPDATE_CHECK` | 0 | `false` | PASS |
| Egress probe inside webserver | `curl https://example.com` | 6 | HTTP 000, `Could not resolve host` (internal network, no DNS/NAT egress) | PASS (no egress) |
| Network internal | `docker network inspect paperless-r92ui_default` | 0 | `internal=true` | PASS |
| Served settings payload (HTTP) | authenticated `GET /api/ui_settings/` inside webserver, parsed | 0 | HTTP 200, `update_checking` present, `backend_setting=false` (JSON) | PASS |
| Host reachability of bridge IP | `curl -H 'Host: paperless.local' http://<webserver-ip>:8000/accounts/login/` from host | 0 | HTTP 200 | PASS |
| Browser load + login | headless Chromium 156.0.8078.129 (`--headless=new`, CDP port 9223, `--host-resolver-rules MAP paperless.local <webserver-ip>`), driven by a Node 22 CDP script (built-in WebSocket; Playwright is not installed in this environment and was not used). Navigated to `/accounts/login/`, filled fields `name=login` / `name=password`, submitted | CDP_EXIT=0 | `AFTER_LOGIN href=http://paperless.local:8000/dashboard title=Dashboard - Paperless-ngx` | PASS |
| UI loads | same browser session, navigate `/`, poll DOM, 15 s settle, screenshot | CDP_EXIT=0 | `UI_STATE bodyLen=788`, snippet `Paperless-ngx v3.5.1 ... Paperless-ngx is running!`; screenshot 101656 B, viewed (Dashboard rendered; not committed). `LOCALSTORAGE {}` | PASS - **browser execution** (real Chromium, not bundle-only) |
| No update-check network call | CDP `Network.requestWillBeSent` capture over login + UI load + 15 s settle | CDP_EXIT=0 | `REQUEST_TOTAL 28`, `GITHUB_OR_UPDATECHECK_REQUESTS []`, `EXTERNAL_REQUESTS []` (no github.com, no update-check URL, nothing off-host) | PASS |
| Settings payload seen by the browser | CDP `Network.getResponseBody` for `/api/ui_settings/` | CDP_EXIT=0 | `update_checking: {enabled: false, backend_setting: false}` | PASS |
| Published port under internal network | `ss` for host port 18084 | - | absent, as documented for `internal: true` on Compose 2.26 (browser reached the webserver via its bridge IP, above) | PASS (expected) |
| Teardown | `docker compose ... down -v` (EXIT trap) | 0 | containers/volumes/network removed; verified afterwards: no `paperless-r92ui` containers, volumes or networks, ports 18084/9223 free | PASS |

`BROWSER_VERDICT uiLoaded=true githubOrUpdateCheck=0 external=0`,
`CDP_EXIT=0`.

Not run in this addendum, honestly: the bundle-module fallback under
Node was **not** used (the preferred headless-browser path existed
and ran, so fallback (2) was unnecessary); ingestion/OCR was not
exercised (no documents in this run - covered by the runs above);
a longer dwell than login + load + 15 s settle was not observed.

### STATIC/RERUNNABLE - `tests/paperless/test_browser_ui_offline.py`

Stdlib unittest, no stack/network/browser: asserts the offline
override pins `PAPERLESS_ENABLE_UPDATE_CHECK=false` and
`internal: true`, the base image is digest-pinned, profile-A limits
are present, `docker compose config` renders the same flag/internal/
limits when Docker is available (skipped otherwise), and this
addendum keeps the LIVE RUN vs STATIC/RERUNNABLE classification.
Suite result with this change (2026-12-11): new file alone
`python3 -m unittest tests.paperless.test_browser_ui_offline -v` ->
Ran 6 tests, OK, exit 0; full suite separately
`python3 -m unittest discover -s tests/paperless` -> Ran 66 tests,
OK, exit 0.

