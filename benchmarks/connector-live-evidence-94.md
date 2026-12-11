# #94 live residuals: disposable-stack evidence (2026-12-11)

Live follow-up to the offline residuals in
`docs/document-intelligence/second-brain-connector.md` section 7 and
`benchmarks/connector_residual_check.py`. Synthetic fixtures only;
disposable local stack, torn down afterwards; no leftover
containers/ports/volumes; no production state touched. Backend code
lives in `darkrei08/pi-second-brain-backend`; this repo records
evidence and the disposable-stack config fix only.

## Verdicts

| Residual | Verdict | Evidence below |
|---|---|---|
| Live webhook delivery | PASS | Final run: Paperless `Webhook sent`, connector HTTP 200, document ingested via webhook (doc 7) |
| Reconcile scheduler | PASS (in-engine implementation) | Backend PR #3 (`ca13848a21d7958169254bf1f3a96ce1e52e0f5d`): `startScheduler`/`stopScheduler`, 6 lifecycle tests. Deployed host/cadence remains an operator decision |
| Minimal permission set (dedicated connector user) | PASS (pinned live) | Exactly `documents.view_document` suffices for list/get/trash; tags endpoint 403 (not used by client); create 403 |
| Live `archive_checksum` equivalence via API | NOT VERIFIED (API) | API v10 does not expose `archive_checksum` on version entries or the root (verified live on txt/pdf/png and again in section 9). Recorded separately from the DB/file/offline equivalence below |
| Live `archive_checksum` DB/file/offline equivalence | PASS | Section 9: Paperless DB `archive_checksum` equals sha256 of the archive file in the container, and the connector offline/engine tuple carries the same value |
| Postgres connector store adapter | PASS | Section 9: backend `feat/pg-store-94` implements the opt-in Postgres adapter (env flag, Map default unchanged); unit 9/9 + live postgres:16 integration 1/1, exit 0 |

## Disposable stack (exact commands)

From `stacks/paperless/` with a disposable git-ignored `.env`
(synthetic secrets, `PAPERLESS_PORT=18081`,
`PAPERLESS_URL=http://localhost:18081`):

```bash
docker compose -p paperless-conn94 -f compose.yaml \
  -f compose.profile-a.yaml -f compose.webhook-local.yaml up -d
# exit 0; webserver/db/broker healthy; webserver 127.0.0.1:18081->8000
```

`compose.webhook-local.yaml` (new, this PR) is the only stack-config
fix committed here: `extra_hosts: host.docker.internal:host-gateway`
plus explicit `PAPERLESS_WEBHOOKS_ALLOW_INTERNAL_REQUESTS=true` and
`PAPERLESS_WEBHOOKS_ALLOWED_PORTS=18099`. The base compose has no host
route, so from inside the webserver container a webhook to
`host.docker.internal` cannot resolve/connect without it.

Superuser (synthetic, disposable DB only):
`docker exec -e DJANGO_SUPERUSER_USERNAME=live94admin -e DJANGO_SUPERUSER_PASSWORD=... paperless-webserver python /usr/src/paperless/src/manage.py createsuperuser --noinput`
exit 0 (`Superuser created successfully.`); token via
`POST /api/token/` exit 200.

Connector side: the real backend engine + `createWebhookHttpHandler`
behind a disposable HTTP capture wrapper on port 18099 (host process,
fake deterministic embedder, synthetic boundary `synthetic-live94`).

## Webhook attempts: root causes, in order

Workflow shape (v3.5.1, verified live): `POST /api/workflows/` ->
201, nested `"actions":[{"type":4,"webhook":{...}}]`, trigger
`{"type":2}` = Document Added. Four independent causes sat between
that shape and a delivery; each was isolated by logs:

1. **`use_params` defaults to `true` and the body is then ignored.**
   v3.5.1 `execute_webhook_action` (`documents/workflows/actions.py`):
   `if webhook.use_params: ... elif webhook.body: ...`. The
   2026-12-11 discovery stored `use_params:true` with a body set, so
   the sender would post an empty params dict. Fix (workflow config):
   `"use_params": false`. Stored webhook echoed back
   `{"url": "http://host.docker.internal:18099/webhook", "use_params": false, ...}`.
2. **No host route from the container.** Base `compose.yaml` had no
   `extra_hosts`; fixed by `compose.webhook-local.yaml` above.
3. **Listener bound to loopback only.** Pass 1 (connector on
   `127.0.0.1:18099`): Paperless log
   `Task send_webhook received` (12:11:16) then
   `Failed attempt sending webhook to http://host.docker.internal:18099/webhook: [Errno 111] Connection refused`
   and celery retries; the container dials the docker gateway IP, not
   host loopback. Fix (disposable only): bind `0.0.0.0:18099` on the
   host listener. Never do this outside a disposable local stack.
4. **`as_json:true` double-encodes a string body.** Pass 2: POST
   delivered with wire body `"{\"doc_id\": 3}"` (a JSON *string*:
   `send_webhook` sets `json=data` where `data` is the rendered body
   string), connector replied 400 `ignored-no-id` on every celery
   retry; Paperless logged `Client error '400 Bad Request'`. Fix
   (workflow config): `"as_json": false`, body template
   `{"doc_id": {{doc_id}}}` sent raw.

(Also hit and fixed in the disposable driver only: host header
`127.0.0.1` -> `DisallowedHost` because `PAPERLESS_URL` pins
`localhost` for `ALLOWED_HOSTS`; use `http://localhost:18081`.)

### Final run (PASS)

Workflow `as_json:false` created (201, stored values echoed), then a
synthetic `.txt` upload (`POST /api/documents/post_document/` -> 200):

```text
POST /webhook content-type=undefined body={"doc_id": 7}
RESP 200
[INFO] [paperless.workflows.webhooks] Webhook sent to http://host.docker.internal:18099/webhook
```

Connector ingestion from that POST alone (no reconcile):

```json
{"natural_key": "synthetic-live94|paperless-live94|7",
 "state": "active", "root_id": 7,
 "tuple": {"version_id": 7,
   "checksum": "bdcb3fda6d36956fcf38110d123fc75da1e558a605f018166088dbd0822e411a",
   "archive_checksum": null, "segments": 1}}
hit text: "SYNTHETIC94FINAL<ts>\nFinal live webhook proof for issue 94."
```

Direct curl replay of `{"doc_id": 3}` also returned HTTP 200
(`noop`/`alias`), confirming handler idempotency on the live stack.

## Minimal permission set (pinned live)

Dedicated user `second-brain-connector` created in the disposable DB
with exactly one global permission, `documents.view_document`
(`get_all_permissions()` printed `['documents.view_document']`), doc
owner cleared (ownerless = visible to any authorised user), token via
`POST /api/token/` (200):

| Operation (client call) | Result |
|---|---|
| `GET /api/documents/?full_perms=true` (`listDocuments`) | 200, doc listed |
| `GET /api/documents/{id}/` (`getDocument`) | 200, content present |
| `GET /api/trash/` (`listTrash`) | 200, `count: 0` |
| `GET /api/tags/` (not used by the client) | 403 (expected; client never calls it) |
| `POST /api/documents/post_document/` (must be denied) | 403 `Insufficient permissions` |

Pinned minimal set for the connector client operations:
**`documents.view_document` only.** (Pinned for list/get/trash;
reconcile uses the same three calls.)

## `archive_checksum` live observation

- `.txt` doc: API `versions:[{id, added, version_label, checksum, is_root}]`
  - no `archive_checksum` key; DB `archive_checksum=None`.
- Born-digital `.pdf` doc: same API shape; DB `archive_checksum=None`
  (text layer present, no archive generated).
- `.png` (no text layer) doc: OCR ran, DB row
  `archive_checksum=d8bc410a99f2cc2f3794fa05ee2c85f990a43f47dba65fa31057397dbe86cecd`,
  `archive_filename=0000005.pdf`, content OCR'd
  (`SYNTHETIC94 PNGARCHIVED4`). API detail for that doc still exposes
  no `archive_checksum` (version entries lack the key; root keys carry
  `archived_file_name` only).

Verdict: DB-level presence PASS for OCR'd images; **API equivalence
NOT VERIFIED** because API v10 serialises no `archive_checksum` for
the connector to compare. The offline tuple path remains PASS.

## Scheduler evidence (backend PR)

Backend branch `feat/connector-scheduler-94`, commit
`ca13848a21d7958169254bf1f3a96ce1e52e0f5d`, PR
https://github.com/darkrei08/pi-second-brain-backend/pull/3 (base
`dev`, where PR #1/#2 landed; repo default `main` receives merged
`dev`, verified with `gh repo view`). Implementation: frequent sweep
+ daily full reconcile via `setInterval` + `unref()`, cadence via
options or `PAPERLESS_CONNECTOR_RECONCILE_INTERVAL_MS` /
`PAPERLESS_CONNECTOR_FULL_RECONCILE_INTERVAL_MS`, started/stopped
with the connector lifecycle (`startScheduler`/`stopScheduler`),
overlap-skipping, error-contained. Both cadences run the same
authoritative full-diff `reconcile()` (no separate `modified__gte`
mode yet - stated honestly in the backend README).

```bash
node --test test/connectors/paperless-scheduler.test.js
# tests 6 / pass 6 / fail 0, exit 0
node --test test/connectors/paperless.test.js test/connectors/paperless-scheduler.test.js
# tests 23 / pass 23 / fail 0, exit 0
npm test
# tests 197 / pass 164 / fail 0 / skipped 33, exit 0
```

Manual `reconcile()` also ran live against the disposable stack
(HTTP 200, classifications `create`/`alias`, cursor advanced) during
the driver passes above.

## Teardown (verified)

```bash
docker compose -p paperless-conn94 ... down -v   # exit 0
```

All containers, volumes (`data/media/export/db-data`) and the network
removed; disposable `.env` deleted; post-checks showed no
`paperless` containers and no listeners on 18081/18099; no connector
processes left. GGA pre-commit hook ran on both commits (backend:
first attempt FAILED on stale `.ai/changelog.md`, fixed with a
changelog entry, second attempt PASSED; no `--no-verify`).

## Postgres adapter + live archive_checksum (2026-12-11 follow-up, #94)

Second follow-up run, same day. Backend branch `feat/pg-store-94`
from `origin/dev` (8862860) in `darkrei08/pi-second-brain-backend`;
this branch `fix/pg-evidence-94` in the playbook. Synthetic fixtures
only; both disposable stacks torn down; no leftover containers.

### Postgres connector store adapter: PASS

`pg` was already a declared dependency (`package.json` `"pg":
"^8.23.1"`, `node_modules/pg` 8.23.1 verified before writing code),
so the adapter uses it via dynamic import at `init()` with a clear
error if the package is missing. New files:
`src/connectors/paperless/postgres-connector-store.js`
(`createPostgresConnectorStore` + `createConnectorStoreFromEnv`:
`CONNECTOR_STORE=postgres` + `DATABASE_URL` selects Postgres, unset/
`memory`/`map` returns the Map store unchanged, unknown values and
missing `DATABASE_URL` throw clear errors), unit tests
`test/connectors/postgres-connector-store.test.js`, integration test
`test/integration/postgres-connector-store.test.js`. Design: same
method names and synchronous call shape as the Map store (cache loaded
by `await store.init()`, write-behind upserts to self-created
`connector_documents`/`connector_aliases`/`connector_quarantine`/
`connector_cursor` tables, `await store.flush()` full-sync, `close()`
flushes). The sync engine is not rewired to call `flush()`; that
limitation is documented in the backend README.

```bash
node --test test/connectors/postgres-connector-store.test.js
# tests 9 / pass 9 / fail 0, exit 0 (CRUD equivalence vs Map, fake-pool round-trip, env-factory cases)
node --test test/connectors/paperless.test.js test/connectors/paperless-scheduler.test.js
# tests 23 / pass 23 / fail 0, exit 0
npm test
# tests 207 / pass 173 / fail 0 / skipped 34, exit 0 (skipped includes the DB-gated integration file)
docker run --rm -d --name pg94-it -e POSTGRES_PASSWORD=synthetic94 -p 127.0.0.1:15494:5432 postgres:16
# exit 0 (image pulled: postgres:16)
TEST_DATABASE_URL=postgres://postgres:synthetic94@127.0.0.1:15494/postgres node --test test/integration/postgres-connector-store.test.js
# tests 1 / pass 1 / fail 0, exit 0 (live CRUD + persist + reload + alias delete)
node --test test/integration/postgres-connector-store.test.js   # no DATABASE_URL set
# tests 1 / skipped 1, exit 0 (graceful skip)
docker rm -f pg94-it
# exit 0; post-check: pg94-it absent from docker ps
```

### Live archive_checksum (OCR'd PNG): DB/file/offline PASS, API NOT EXPOSED

Disposable stack from `stacks/paperless/` (project `paperless-pg94`,
`PAPERLESS_PORT=18094`, synthetic `.env`, profile-a override):

```bash
docker compose -p paperless-pg94 -f compose.yaml -f compose.profile-a.yaml up -d
# exit 0; login page poll reached 200
# superuser via createsuperuser --noinput (exit 0 after DJANGO_SUPERUSER_EMAIL set); token via POST /api/token/
# synthetic PNG (PIL, marker "SYNTHETIC94 ARCHIVE CHECKSUM") via POST /api/documents/post_document/ -> HTTP 200
docker exec paperless-db psql -U paperless -d paperless -c "SELECT id, checksum, archive_checksum, archive_filename FROM documents_document"
docker exec paperless-webserver sha256sum <archive file in container>
node /tmp/pg94-connector-check.mjs   # resolveEffectiveVersion + real engine reconcile vs the live values
# exit 0
docker compose -p paperless-pg94 ... down -v
# exit 0; post-check: no paperless containers, no paperless-pg94 volumes; disposable .env deleted
```

Recorded values (doc 1, OCR content begins `SYNTHETIC94 ARCHIVE CHECKSUM`):
`checksum=a15376ee28bdb019359b0777e3e591f1b813db60a87f9acff87fa2e1f7a019b8`,
DB `archive_checksum=d105fe3b69df1be3f644069ab811a7f6a73522ce4d8e923458b84ce9fa2f1bb3`,
`archive_filename=0000001.pdf`, archive-file sha256 in the webserver
container `d105fe3b69df1be3f644069ab811a7f6a73522ce4d8e923458b84ce9fa2f1bb3`
(equal). Connector check (exit 0): live API effective
`archive_checksum=null`; offline `resolveEffectiveVersion` with the DB
value equals DB; engine reconcile (`create`) tuple
`archive_checksum` equals DB and equals the file sha256; engine tuple
`checksum` equals DB `checksum`. API v10 detail (HTTP 200): root has
no `archive_checksum` key, no version entry carries one,
`archived_file_name` is present (`2026-12-11 pg94-synthetic.pdf`).
Verdict split: live archive_checksum equivalence (DB/file/offline)
PASS; archive_checksum via API: NOT VERIFIED (not exposed), so the
connector live tuple component stays `null` until Paperless exposes it.
