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
| Live `archive_checksum` equivalence via API | NOT VERIFIED | API v10 does not expose `archive_checksum` on version entries or the root (verified live on txt/pdf/png). DB-level presence PASS for the OCR'd PNG (value recorded below); the connector tuple component therefore stays `null` live |
| Postgres connector store adapter | NOT VERIFIED (superseded by the 2026-12-11 closure addendum below) | Was: in-memory `Map` store only; adapter since built in the backend, see addendum |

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

## Closure addendum (2026-12-11, #94 V0-7 residual)

Backend Postgres connector store adapter (`pi-second-brain-backend`,
commit `9c82ec421569cfc9e3f95b8c5d229784c6bbad3a`, branch
`feat/pg-store-94` on base `dev` `8862860`; verified in an isolated
worktree on branch `test/94-v07-connector` at the same commit, no new
backend commit in this closure):

```text
node --test test/connectors/paperless.test.js \
  test/connectors/paperless-scheduler.test.js \
  test/connectors/postgres-connector-store.test.js
# tests 32 / pass 32 / fail 0, exit 0   (fake-pool unit tests)

npm test
# tests 207 / pass 173 / fail 0 / skipped 34, exit 0
# (34 skipped = DB-gated integration tests; worktree needs the main
#  checkout's node_modules for the declared `pg` dependency)
```

Live disposable-Postgres integration (synthetic password only, port
bound to loopback, container removed afterwards):

```bash
docker run --rm -d --name pg-conn94 -e POSTGRES_PASSWORD=synthetic \
  -p 127.0.0.1:15494:5432 postgres:16          # exit 0
docker exec pg-conn94 pg_isready -U postgres  # accepting connections
TEST_DATABASE_URL=postgres://postgres:synthetic@127.0.0.1:15494/postgres \
  node --test test/integration/postgres-connector-store.test.js
# tests 1 / pass 1 / fail 0, exit 0
docker rm -f pg-conn94                        # exit 0, no leftover
docker ps --filter name=pg-conn94             # empty
```

Verdict: Postgres store adapter PASS (opt-in via `CONNECTOR_STORE=postgres`;
in-memory store remains the default). Supersedes the NOT VERIFIED row
above and spec section 8.

Live Paperless revoke/restore/kill-webhook drill: NOT RUN in this
closure. Shipped as a runnable script instead:
`benchmarks/connector_live_drill_94.py` (localhost-only, synthetic
docs, env-only tokens). Verified here without network:
`--dry-run` exit 0; non-localhost `PAPERLESS_URL` refused exit 2;
missing env exit 2; `py_compile` OK. The live bound "revoked material
stops serving within one reconciliation", restore tuple equality,
kill-webhook convergence and the mass-loss guard therefore remain
PASS (offline synthetic, backend WF-09 tests 2/3/4/8) / NOT VERIFIED
(live) until that drill is run on a disposable stack.

Live `archive_checksum`: accepted limitation (spec section 9), not an
open defect: API v10 exposes no such field and the connector is
API-only by contract, so the live tuple component stays `null`.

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
