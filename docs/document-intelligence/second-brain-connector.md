# Paperless to Second Brain connector contract

**Status:** Specification (WF-09, issue #72), implementation landed
2026-12-11 in `pi-second-brain-backend` PR #1 (`feat/paperless-connector`,
Tier T core: client, sync engine, in-memory store, 16 tests over the
section-6 list; Postgres adapter NOT RUN - interface only). Live
addenda 2026-12-11 (disposable v3.5.1 stack): trash route literal is
`GET /api/trash/` (200, paginated, `deleted_at` per row); `DELETE`
soft-delete does **not** bump `modified` (full id-set diff is therefore
the only reliable deletion detector, as section 1 assumed); API v10 root
carries `content` + `versions[]` (per-version `checksum`, no root
checksum), permissions field is `permissions`. Live webhook delivery
NOT RUN (workflow created via API, no POST observed within ~150 s -
params-mode/host-routing cause undetermined). The implementation lives in
`pi-second-brain-backend`, never here (WF-01). **Evidence:** Paperless facts are `PASS-static`
- verified at tag v3.5.1 via `gh api …/contents/…?ref=v3.5.1`, no live instance (**NOT RUN**).
Backend capabilities (SHA-256 identity, 1200-char segmentation, parser normalisation,
pgvector+FTS, citation resolver) are taken from the WF-02 audit of `pi-second-brain-backend`
`main` and are not re-verified here. Design choices are labelled PROPOSED.

Verified facts relied on: five workflow triggers and no delete/permission trigger
(`docs/usage.md#workflow-trigger-types` @v3.5.1); the webhook action POSTs with placeholders
including `{{doc_id}}` for added/updated documents (`usage.md#workflow-action-webhook`);
`Document.content` is whole-document text only, with `checksum`/`archive_checksum` (64-char)
per file version, `modified` auto-now, and soft-delete via `deleted_at`
(`src/documents/models.py:216,250-313`); document **versions** are new in API v10 - the root
holds shared metadata, a version holds checksum and content, `?version={id}` selects one and
`versions[]` lists them (`docs/api.md#Document-Versions`); list filters include
`modified__gte`/`lt`, ordering includes `modified,id` (`filters.py:855ff`, `views.py:1007-1020`);
pagination defaults to 25 with a `page_size` parameter capped at 100000
(`src/paperless/views.py:61-64`); `full_perms=true` returns `owner` plus `set_permissions`
(`docs/api.md#Permissions`); trash is a separate list with restore/empty via POST, default
empty delay 30 days (`views.py` TrashView, `usage.md#Document-Trash`); Token auth is
`Authorization: Token …` with `Accept: …;version=10` (`docs/api.md#Authorization,#API-Versioning`);
ownerless objects are visible to any authorised user and tag permissions do not cascade
(`usage.md#Permissions`). The trash list route literal is NOT VERIFIED.

## 1. Transport choice: hybrid webhook hint plus scheduled reconciliation (PROPOSED)

| Option | Latency | Delete/revoke detection | Missed-event safety | Verdict |
|---|---|---|---|---|
| (a) REST polling only | Poll interval | Id-set diff only | Self-healing | Rejected alone: slow for create/update, wasteful |
| (b) Webhooks only | Immediate | **None** - no such trigger exists | A lost POST is a lost change | Rejected: silently stale on delete/revoke |
| (c) **Hybrid** | Webhook for added/updated; reconciliation at most 24 h for everything | Full visible-id plus trash diff | Cursor reconciliation recovers | **Chosen** |

Deletions and revocations are not events; they are diffs. PROPOSED detection, run on schedule:
(1) enumerate visible ids with `GET /api/documents/?ordering=id&page_size=1000` (id, modified,
checksum, archive_checksum, versions, owner, `full_perms=true`); (2) enumerate trash ids via
the TrashView list. Visible-set minus previous set, absent from trash, means hard-deleted **or**
permission-revoked (indistinguishable from this user alone; section 5's guard decides);
previous intersect trash means trashed; previous intersect visible with a changed permission
snapshot means revoke/grant. Cost, ESTIMATE arithmetic only: `ceil(N/1000)` list requests per
full pass (10k documents is about 10 requests; payload grows with `full_perms`), with no
per-document fetches unless a revision tuple changes. A `modified`-only cursor cannot detect
deletion (the record leaves the list; whether soft-delete bumps `modified` is NOT VERIFIED),
so the full id-set diff is authoritative and the modified cursor is only a fast path. An
exporter-manifest diff (section 4) is an offline audit, never the runtime path.

## 2. Change-class table (PROPOSED reactions, testable assertions)

| Class | Detection | Second Brain reaction | Assertion (test) |
|---|---|---|---|
| Create | Webhook Added, or a new id in the diff | Ingest per section 3; segments and embeddings built | Exactly one backend document per natural key; segment count > 0 if and only if content is non-empty |
| Content update | Webhook Updated, or the (effective version id, checksum, archive_checksum, normalised-text hash) tuple changes | New backend version; old segments superseded atomically at commit | Retrieval returns only new-version segments; old citations resolve to a `superseded` stub, never to old text |
| Metadata-only | `modified` changed, revision tuple identical | Update the metadata projection only | Segment ids, embedding row ids and citation ids byte-identical before and after |
| Permission revoke | Permission snapshot diff, or an id vanishes from the visible set and is not in trash | **Fence immediately** (`access_revoked`, excluded from all retrieval), then purge derived data in the same job | Post-reconciliation: 0 hits for any query matching only that document; after purge: 0 chunk/embedding rows for the urn |
| Delete (trash) | Id in the trash list | Fence plus tombstone; purge derived data | As revoke; the citation resolver returns a `deleted` stub |
| Hard delete (trash emptied) | Id in neither list, present before | Confirm the tombstone is permanent; purge the audit stub only | Identical to the delete row; no resurrection on the next diff |
| Restore from trash | Id leaves trash, re-enters the visible set | If the revision tuple equals the tombstone tuple: un-tombstone, no re-embed. Otherwise treat as a content update | Segment ids unchanged in the equal-tuple case; embeddings not recomputed (row-id assertion) |

## 3. Identity and provenance

One natural key per unit of identity, exactly as WF-04 defines it. The connector is a
*producer* of manifests for Paperless roots, so:

```
natural_key  = <tenant_boundary_class>|paperless-<instance>|<root_document_id>
backend_urn  = urn:pi-second-brain:paperless:<boundary_class>/paperless-<instance>/<root_id>
version_ref  = urn:…/<root_id>#v<effective_version_document_id>
```

The `|`-joined natural key is the single derivation rule fixed by WF-07 for all of map #63
(components must not contain `|`). The boundary class comes from the beside-Paperless
manifest/config, mirrored by a Select custom field and/or a `boundary:<value>` tag
(ingestion contract); Paperless permissions enforce visibility, they do not classify.

**Root identity and the WF-04 invariant (read carefully - an earlier draft conflated these).**
WF-04's no-op invariant is *same natural key + same `original_file` hash*. A new Paperless
root id is a new natural key **by construction**, so it is an `initial` document: neither a
duplicate nor ambiguous, and it never quarantines for lack of a `supersedes` link
(`supersedes_content_hash` only governs versions *within* one natural key). Conflating the
two produced a spec that quarantined every legitimately new root with a differing hash.

Cross-root deduplication is therefore an **additional connector policy**, declared as such,
not the WF-04 invariant:

- **Policy `cross_root_hash_dedup` (PROPOSED, scoped to one deployment namespace within one boundary class):** if a new root's
  `original_file` hash already exists as an accepted document under a different natural key
  **in the same boundary class**, the connector records it as an alias of the existing
  backend document (no second segmentation/embedding) and notes the alias in provenance.
  Across boundary classes it never dedups: the same bytes in two tenants are two documents.
- A new root with a differing hash is simply a new `initial` document. No quarantine.
- A new *version* on the same root is a `revision` with `supersedes_content_hash` set to the
  prior `original_file` hash (WF-04). `rescan` applies at the Paperless-ingest layer (WF-08/
  WF-04 producers), not at the connector: Paperless versions do not distinguish a re-scan
  from a re-issue, and the connector must not guess.

Version identity is (`checksum`, basis `original_file`) and (`archive_checksum`, basis
`archived_pdfa`) of the **effective version** resolved by the API (latest by default,
`?version=` PASS-static); a `normalised_text` SHA-256 is computed beside Paperless over the
retrieved `content` - Paperless stores no such hash.

Two-tier provenance, never mixed for one version:

- **Tier T (default):** text is Paperless `content` (whole-document only, PASS-static).
  Segments cite backend urn + segment id + codepoint offsets into the normalised text + text
  hash (WF-07 framing). No page/bbox claim is ever emitted.
- **Tier P:** only when a backend layout re-parse ran for a WF-05-approved document class.
  Per WF-05 Route B's binding rule, that re-parse takes the **archive PDF/A (which already
  carries the flobernd OCR text layer) as input with OCR inside the re-parse engine
  disabled**, and segments cite page+bbox from its blocks with parser id/version and input
  checksum recorded. Tier P supersedes Tier T for that version.

No second OCR path, stated precisely: the connector never runs OCR and is never given OCR
output. The Paperless-side OCR writer selected under the WF-16 gates (Tesseract/OCRmyPDF baseline until flobernd's benchmark gates pass - see the plugin matrix supersession note) is the sole OCR (plugin matrix). A Tier P
re-parse is a *layout* pass over already-OCR'd text with its OCR stage off (WF-05), not an
OCR route; if a future WF-05 class ever required OCR inside a re-parse, that class would need
an explicit exception recorded in WF-05 and here, and the "no second OCR" claim would be
withdrawn rather than stretched. MinerU/Chandra paths stay benchmark-only per the licence
register.

## 4. Cursor and reconciliation contract (PROPOSED)

- **Cursor** = the tuple `(modified, id)` of the last fully processed list row, plus the full
  `{id -> revision tuple, permission snapshot hash}` state from the last completed full diff.
  Ordering `modified,id` is index-backed (PASS-static `ordering_fields`); `modified` ties and
  mid-scan edits break offset paging, so scans are two-phase: collect the id+tuple snapshot
  first, then fetch content/downloads only for changed ids.
- **Advance rule:** the cursor advances only after a durable ingest ack (segments and
  embeddings committed, or quarantined with a reason code). A webhook is a hint only:
  re-fetch by id, compare the tuple, ingest if and only if changed - duplicates and
  out-of-order deliveries are therefore no-ops.
- **Missed webhook:** recovered by an hourly `modified__gte=<cursor - 5 min overlap>` sweep,
  then a daily full diff (id-set + trash + permission snapshots). The overlap window is
  PROPOSED; clock skew between hosts is NOT VERIFIED and is absorbed by the overlap plus tuple
  comparison.
- **Backfill:** API paging (above) is the connector path: permission-scoped, resumable by
  cursor, metadata-first so unchanged corpora cost zero content fetches. The exporter manifest
  (`document_exporter`, `manifest.json`, `-c` checksum compare, `-d` deletes extraneous files;
  `administration.md#exporter`, PASS-static) is rejected as runtime transport: it needs
  host/CLI access, its generation cost is O(corpus bytes), and whether it respects per-object
  permissions is NOT VERIFIED. It is approved only as a one-off seed/audit where filesystem
  access already exists; manifest ids and revision tuples are then diffed identically.
- **Rate limits/backpressure:** no throttling is documented in `docs/api.md` (NOT VERIFIED).
  Client-side PROPOSED: `page_size` 1000, concurrency 2, exponential backoff on 429/5xx, and
  ingestion as a bounded queue feeding the one-heavy-worker schedule (Profiles A/B,
  inference selection) - the connector never triggers embeddings synchronously.

## 5. Auth (PROPOSED)

A dedicated user `second-brain-connector` (synthetic name): Token auth (PASS-static), global
**View Documents** only, plus view rights on tags/types/custom-fields as needed (the minimal
set is NOT VERIFIED and must be pinned in the benchmark), no Add/Edit/Delete, no
Workflows/Mail/Admin, not a superuser. The token lives in the deployment secret store, is
never logged, and rotates by re-issue; `POST /api/token/` is used only at bootstrap.
Operational prerequisite (NOT VERIFIED workaround): owned documents are invisible to this user
unless owner-granted view, so the deployment must assign owner/grants via a workflow, since
ownerless-implies-visible helps only ownerless documents. **Boundary check before retrieval:**
the backend denies any query whose corpus boundary differs from the document's mapped boundary
class, and any document in `access_revoked`/trashed state, regardless of Paperless grants.

Token/permission shrink handling, with the two cases kept distinct:

- **401/403 (credential failure):** pause the connector, alert, **no tombstoning**.
- **Single-document revoke (explained vanish):** the id is in trash, or its permission
  snapshot diff names exactly it. Fence immediately and purge derived data in the same job
  (section 2). This is the normal path and is not gated.
- **Mass vanish (unexplained):** if a full diff loses more than 20% of previously visible ids
  not explained by trash, abort any purge, fence the vanished set as `access_revoked`
  (retrieval-safe, data retained), and require operator confirmation before classifying them
  as deletions. The 20% figure is a PROPOSED heuristic, not a measurement: its rationale is
  that legitimate mass deletion/revocation above a fifth of a corpus in one reconciliation
  interval is far outside any plausible operational accident rate, while a credential shrink
  produces exactly this signature. It must be tuned against observed reconcile diffs before
  it is trusted, and it is a deployment config value, not a constant.

## 6. Deliverable test list (implementation acceptance)

1. **Deletion cleanup:** trash a document, then within one reconciliation expect 0 retrieval
   hits, chunks/embeddings purged, citation stub `deleted`; empty the trash and expect it to
   stay deleted.
2. **Revocation:** remove the connector's view grant on one document, expect fencing before
   purge and 0 hits; restore the grant and expect an idempotent re-ingest with the checkpoint
   tuple equal, so no re-embed.
3. **Restore from trash:** trash a document, reconcile (fenced, purged), restore it unchanged,
   reconcile, and expect retrieval to return with **segment ids identical to the pre-trash
   ids and embedding row ids unchanged** (no re-embed). Then restore a *modified* copy and
   expect the content-update path instead (new version, old citations stubbed `superseded`).
4. **Missed webhook:** ingest with the webhook receiver down and expect the hourly sweep to
   converge to the same backend state as the webhook path (state-equality assertion).
5. **Duplicate delivery:** the same webhook three times, plus two versions out of order, expect
   one commit per version and no duplicate segments.
6. **Revision, and the three root cases:** a new version on the same root is a `revision` with
   `supersedes_content_hash` linking the prior hash and old citations stubbed; a new root with
   an identical `original_file` hash in the same boundary class hits `cross_root_hash_dedup`
   (alias recorded, no second segmentation); a new root with a differing hash is a new
   `initial` document and is **not** quarantined.
7. **Metadata-only:** a title/tag change leaves segment and embedding ids unchanged.
8. **Mass-loss guard:** simulate a token shrink that hides > 20% of ids and expect the guard
   to fire, purge nothing, and fence the vanished set pending operator confirmation.
9. **Boundary isolation:** a document whose mapped boundary class differs from the querying
   corpus is never retrievable cross-boundary, including via `cross_root_hash_dedup`.

**NOT VERIFIED / NOT RUN:** any live v3.5.1 API behaviour, the trash route literal, whether
soft-delete bumps `modified`, exporter permission scoping, the minimal permission set, rate
limits, clock-skew bounds, and all costs (ESTIMATE arithmetic). Nothing was installed,
contacted, or written for this specification.

## 7. Residual verdicts (2026-12-11 addendum, #94)

Residuals left open by the 2026-12-11 implementation comment on #94,
re-checked offline against `pi-second-brain-backend` `origin/dev`
(`27b25b7`, merge of backend PR #2). Offline guard:
`benchmarks/connector_residual_check.py` (doc-level only; it proves no
live behaviour). Backend re-run 2026-12-11 (synthetic fixtures only, no
live Paperless): `node --test test/connectors/paperless.test.js` -
17/17 pass, exit 0; full backend suite after `npm install` - 191 tests,
158 pass, 0 fail, 33 skipped, exit 0.

| Residual | Verdict | Evidence |
|---|---|---|
| Dead conditional in `ingestDetail` (GGA note) | PASS | Removed in backend commit `38ee4e2` (sync-engine.js, 1 deletion), merged via backend PR #2 into `origin/dev` `27b25b7`; the dead conditional cleanup is done, not re-done here |
| Archive_checksum path: PASS (offline) | PASS | `tupleKeyOf` and the list-match compare include `archive_checksum` (`sync-engine.js`); `resolveEffectiveVersion` carries it from the version entry (`paperless-client.js`); covered offline by backend tests 5b and the client test within the 17/17 run above |
| WF-09 test list 1-9 incl. restore and mass-loss guard | PASS (offline) | Backend connector tests 1-9 plus 1b/2b/3a/3b/5b/9b: 17/17 pass, exit 0 (above). Restore equality, revoke fence-then-purge, and the >20% mass-loss guard are synthetic-fixture results, not live runs |
| Duplicate delivery idempotency; missed webhook convergence | PASS (offline) | Backend test 5 (same webhook x3, out-of-order versions: one commit per version), 5b (stale version does not roll back) and test 4 (missed webhook converges to the webhook-path state) within the 17/17 run. Acceptance bound "revoked collection stops serving within one reconciliation" is met at this offline level; the live bound is NOT VERIFIED below |
| Live webhook delivery: NOT VERIFIED | NOT VERIFIED | Disposable-stack attempt (status header above): workflow created via API, no POST observed within ~150 s, params-mode/host-routing cause undetermined. Needs a live disposable Paperless run by the operator; no result is claimed here |
| Postgres store adapter: NOT VERIFIED | NOT VERIFIED | `connector-store.js` `createConnectorStore` is in-memory `Map`s only (interface); no durable Postgres adapter for the connector store exists on backend `origin/dev`. Backend-repo implementation decision, not attempted in this repository |
| Minimal permission set: NOT VERIFIED | NOT VERIFIED | Section 5's dedicated-user set (global View Documents plus view rights on tags/types/custom fields) stays PROPOSED; the minimal set must be pinned against a live instance in the benchmark (spec section 5). Awaiting operator live run |
| Scheduler cadence: NOT VERIFIED | NOT VERIFIED | Section 4 proposes an hourly `modified__gte` sweep plus a daily full diff, and `reconcile()` exists as a manual/reviewable entry point, but no scheduler is implemented in the connector (no interval/cron wiring) and no cadence has been deployed. Deployment cadence and host are an operator decision |
| Live archive_checksum equivalence: NOT VERIFIED | NOT VERIFIED | The offline tuple path is PASS above; equivalence of `archive_checksum` values against a live Paperless v3.5.1 instance was not compared. Needs the operator's disposable live stack |


## 8. Live follow-up verdicts (2026-12-11 addendum, #94)

Live disposable-stack run (synthetic only, torn down; full commands
and outputs in `benchmarks/connector-live-evidence-94.md`). This
section supersedes the NOT VERIFIED rows of section 7 where stated;
section 7 stays as the historical offline record.

| Residual | Verdict now | Evidence |
|---|---|---|
| Live webhook delivery: PASS | PASS | Disposable Paperless v3.5.1 + real backend webhook handler: Paperless logged `Webhook sent to http://host.docker.internal:18099/webhook`, connector replied HTTP 200 to `{"doc_id": 7}`, and doc 7 was ingested by the webhook alone (active, 1 segment, marker text retrievable). Four causes isolated and fixed in disposable config only: `use_params` default ignores the body (set `false`), missing host-gateway `extra_hosts` (new opt-in `stacks/paperless/compose.webhook-local.yaml`), loopback-only listener bind (connection refused via gateway IP), and `as_json:true` double-encoding the string body (set `as_json:false`) |
| Minimal permission set: PASS | PASS (pinned live) | Dedicated user with exactly `documents.view_document`: list 200, get 200, trash 200; tags 403 (client never calls it); document create 403. The client operations need no other global permission |
| Scheduler cadence: PASS | PASS (implementation); deployed host NOT VERIFIED | Backend PR #3 (commit `ca13848a21d7958169254bf1f3a96ce1e52e0f5d`, base `dev`): `startScheduler`/`stopScheduler`, frequent sweep (default hourly) + daily full reconcile via `setInterval` + `unref()`, cadence via options or `PAPERLESS_CONNECTOR_RECONCILE_INTERVAL_MS` / `PAPERLESS_CONNECTOR_FULL_RECONCILE_INTERVAL_MS`, overlap-skip and error containment, 6 new lifecycle tests. Connector suite 23/23, full backend suite 197 tests / 164 pass / 0 fail / 33 skipped, exit 0. Both cadences run the same full-diff `reconcile()`; deployed host/cadence choice remains an operator decision |
| Live archive_checksum equivalence: NOT VERIFIED | NOT VERIFIED (API) | Live on txt/pdf/png: API v10 serialises no `archive_checksum` (version entries or root), so there is nothing for the connector to compare - its tuple component stays `null` live. DB-level presence PASS for the OCR'd PNG (`archive_checksum` + `archive_filename` set). Offline tuple path stays PASS (section 7) |
| Postgres store adapter: NOT VERIFIED | NOT VERIFIED | Unchanged: in-memory `Map` store only; no adapter built in this follow-up |

## 9. Residual closure addendum (2026-12-11, #94 V0-7)

This section supersedes the section 8 Postgres row (sections 7-8 stay as
the historical record). Backend evidence for every verdict below is in
`benchmarks/connector-live-evidence-94.md`, addendum of the same date.

| Residual | Verdict now | Evidence |
|---|---|---|
| Postgres store adapter: PASS | PASS (opt-in; default unchanged) | Backend commit `9c82ec421569cfc9e3f95b8c5d229784c6bbad3a` on `feat/pg-store-94` (base `dev` `8862860`): `postgres-connector-store.js` write-behind adapter, selected only via `CONNECTOR_STORE=postgres` + `DATABASE_URL` (`createConnectorStoreFromEnv`); the in-memory `Map` store stays the default. Unit tests with a fake pool PASS (`postgres-connector-store.test.js` within the 32/32 connector run, exit 0); live integration against a disposable `postgres:16` container PASS (1/1, exit 0, container removed). Full backend suite in the isolated worktree: 207 tests, 173 pass, 0 fail, 34 skipped, exit 0. Cross-process visibility remains cache-bound until `init()` (documented in the adapter header) |
| Live revoke/restore/kill-webhook drill | NOT VERIFIED (live); PASS (offline) | WF-09 tests 2/3/4 (revoke fence-then-purge, restore tuple equality, missed-webhook convergence) and the >20% mass-loss guard (test 8) are synthetic-fixture results in the backend suite (section 7), not live runs. The live bound "revoked material stops serving within one reconciliation" is therefore proven offline only. Runnable drill for a disposable stack: `benchmarks/connector_live_drill_94.py` (localhost-only guard, synthetic docs, env-only tokens; dry-run verified exit 0, live run NOT RUN in this closure). Run it before claiming the bound live |
| Live archive_checksum equivalence: NOT VERIFIED | NOT VERIFIED (accepted limitation) | Accepted limitation, not an open defect: Paperless API v10 serialises no `archive_checksum` (section 8), and this connector is API-only by contract (never direct DB access across applications), so live equivalence cannot be closed through the permitted surface. The tuple component stays `null` live; the offline tuple path remains PASS (section 7). Revisit only if a future Paperless API version exposes the field |
| Duplicate/replayed webhooks (live) | PASS (partial live) | Section 8 live run: single curl replay returned HTTP 200 `noop`/`alias`; offline test 5/5b covers x3 + out-of-order. The full shuffled-replay live drill is step 3 of `benchmarks/connector_live_drill_94.py`, NOT RUN live in this closure |
