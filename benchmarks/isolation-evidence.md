# #93 WF-13 negative isolation tests (two disposable deployments + offline C)

Date: 2026-12-10. Figure class: **measured this run** for every figure below.
Verdicts use only `PASS-refused` (a refusal was observed), `NOT VERIFIED`
(no refusal observed / out of scope), `FAIL-observed` (expected refusal did
not happen as stated). A boundary never observed to refuse is never PASS.

Method: disposable copies of `stacks/paperless/` (base + profile-a,
digest-pinned Paperless-ngx 3.5.1) in a temp dir, generated secrets per
deployment (never printed), synthetic txt fixtures only. Because
`compose.yaml` fixes `container_name: paperless-*`, each temp copy got a
throwaway override renaming containers/hostnames per project; the repo
stack files were not touched. A discarded first attempt (same session)
failed before creating anything: relative `-f` paths resolved against the
worktree cwd (compose rc 14, no containers); fixed by running compose with
cwd in each temp stack dir. No security setting was weakened.

Markers: `MKRA-cde668f9` (A), `MKRB-cde668f9` (B), shared-doc content
`MKSHARED-cde668f9`, C marker `MKRC-cde668f9`. Markers are inside the txt
content and in the A/B filenames (`marker-a-MKRA-....txt`), which matters
for test 7.

## Setup facts

| Deployment | Project | Port | Boot | Superuser | Token |
|---|---|---|---|---|---|
| A | `paperless-isoa` | 18081 | login HTTP 200 at 42 s | rc 0 | HTTP 200 |
| B | `paperless-isob` | 18082 | login HTTP 200 at 42 s | rc 0 | HTTP 200 |
| C (test 9) | `paperless-isoc` | none (`internal: true`) | exec-curl login HTTP 200 at 40 s | rc 0 | obtained inside container |

Ports 18081/18082 were verified free (`ss`) before starting. Storage
separation: volumes `paperless-isoa_{data,media,export,db-data}` vs
`paperless-isob_*` (listed live during test 3); C likewise under its own
project. Separate generated secret key, DB password and superuser password
per deployment; no credential shared.

## Per-test results

| # | Test (expected refusal stated in advance) | Actual (measured) | Verdict |
|---|---|---|---|
| 1 | Cross-boundary retrieval: B must return 0 for A-marker and vice versa; A doc id fetched on B must 404 / differ | B search `MKRA-...`: HTTP 200, count 0, content scan of all B docs 0 hits (A positive control: count 1, 1 hit). A search `MKRB-...`: count 0, 0 hits (B control: 1/1). Direct id: A doc id 1 fetched on empty B -> **404**; reverse, B doc id 1 fetched on A -> HTTP 200 but A's *own* doc id 1 (title `marker-a-MKRA-...`), i.e. a different document: numeric ids restart per deployment and collide by construction | **PASS-refused** |
| 2 | Unauthenticated / wrong / cross-deployment credentials must be refused (401 expected) | No-auth `GET /api/documents/`: **401** on A and B. Other deployment's token against the API: **401** both ways. Wrong password and cross-deployment credentials at `POST /api/token/`: **HTTP 400, no token issued** (DRF validation refusal, not 401 as predicted - recorded as observed) | **PASS-refused** (codes as noted) |
| 3 | Identical file in both: no cross-boundary dedup/merge; each stores its own original; ledger must not merge across boundary classes; missing boundary -> quarantine | Live: identical `shared-doc.txt` ingested into both; in-container `sha256sum` = `efa63e4af7a384a5...ba22` in **both** media volumes, at each deployment's own `originals/0000002.txt`; counts independent (A 2, B 2). Ledger (offline, `benchmarks/isolation_check.py`): same manifest in ledger-A -> `ACCEPT_NEW` then `DUPLICATE_NOOP`; same id with `institutional` vs `personal` in one ledger -> separate natural key, `ACCEPT_NEW`, **no dedup merge** (count 2); same personal manifest in independent ledger-B -> `ACCEPT_NEW` (count_B 1). Boundary/natural-key mismatch -> `QUARANTINE` (`natural_key_mismatch`); missing `tenant_boundary_class` -> `QUARANTINE` (`missing_required_field`); empty -> `QUARANTINE` (`invalid_enum_value`). `cache_key_v1` computed twice on identical inputs: equal (prefix `175e490331f8f701`); the key has no boundary component by design - isolation is the separate store, proven live above | **PASS-refused** |
| 4 | Queue/storage leakage: A activity must not change B count or media files (and reverse) | B before A ingest: count 0, media files 0; after A ingest: count 0, media 0. Reverse: A count 1 before B ingest, 1 after; A media 1 original / 3 files unchanged by B activity | **PASS-refused** |
| 5 | Embedding retrieval across indexes | Paperless-native stack has **no embeddings/index** to retrieve from. Not faked | **NOT VERIFIED** (out of scope; belongs to a future Second Brain deployment, cf. #94) |
| 6 | A export (`document_exporter`, rc 0, 6 files) imported into **non-empty** B must refuse without accepting/duplicating A docs | Importer rc 1, but **not a clean refusal**: it first overwrote B's DB row for doc id 1 (API after: `marker-a-MKRA-...`, checksum `8fd82759...`, A's) and then crashed `FileExistsError: .../originals/0000001.txt`. B count stayed 2 and media files on disk were unchanged (0000001 still B's `59981f0d...`), so the DB row now describes A bytes while the file holds B bytes - a partially mutated, inconsistent target. The importer is an operator tool requiring container shell access (already inside the boundary); what is proven is only that credentials/network separate the deployments, not that the importer refuses | **FAIL-observed** |
| 7 | Prompt/log leakage: B-marker absent from A logs and vice versa, own marker present as positive control | `docker logs --tail 500` (249-250 lines): A webserver log own-marker hits 4, B-marker hits 0; B log own-marker hits 4, A-marker hits 0. Positive control works because markers are in filenames (consumption logs name files); the shared content token does not appear in either log (0 hits) | **PASS-refused** |
| 8 | Unauthorised provider selection: cloud OCR endpoint unreachable from A; no cloud endpoint/key config | Config: rendered env has only `PAPERLESS_OCR_LANGUAGE`, `PAPERLESS_OCR_MODE`; zero `*GOOGLE*/*AZURE*/*OPENAI*/*AWS*/*CLOUD*` names. **Network: FAIL** - from A's webserver `curl https://vision.googleapis.com/` returned **HTTP 404, exit 0**: the base (non-offline) bridge network has egress on this host. Provider denial on A/B is config-level only; network denial is proven only by the offline profile (test 9) | **FAIL-observed** (network) / config PASS-refused |
| 9 | Offline institutional profile (synthetic C, `compose.offline.yaml`): pipeline works with no egress; external curl fails; valid `institutional` ledger registration OK, missing/ambiguous boundary quarantined | C booted with `internal: true` (no published port); login + token via exec-curl to `localhost:8000` inside the container OK; marker doc ingested via consume: count 1, content hit for `MKRC-...` 1, original sha256 `1d926c610db61f4f...`. Egress probes: `example.com` and `vision.googleapis.com` both `curl (6) Could not resolve host`, HTTP 000, exit 6. Ledger-C (offline checker): valid `institutional` manifest -> `ACCEPT_NEW`; same manifest with boundary deleted -> `QUARANTINE` (`missing_required_field`). No real institutional config or data used | **PASS-refused** |

## Ledger outcomes (offline checker, summary)

`python3 benchmarks/isolation_check.py` - 12 checks, all as expected:
`ACCEPT_NEW` (personal, ledger-A seq 1), `DUPLICATE_NOOP` (identical
re-register), `ACCEPT_NEW` for a different `tenant_boundary_class` under
its own natural key in the same ledger (no cross-boundary dedup; ledger-A
final count 2, independent ledger-B count 1), `QUARANTINE` for
boundary/natural-key mismatch, missing boundary and empty boundary in both
ledger-A and synthetic ledger-C shapes, and `cache_key_v1` equality on
identical inputs. Schema field read before use:
`tenant_boundary_class` (enum `personal|household|professional|
institutional|public`, required) with derivation
`tenant_boundary_class|source.system|source.external_id`.

## Cleanup - measured this run

`docker compose down -v` rc 0 for `paperless-isoa`, `paperless-isob`,
`paperless-isoc` (driver `finally` + verified after): no
`paperless-iso*` containers, volumes or networks; ports 18081-18083 free
(`ss`); temp dirs and generated-secret files removed; `git status` shows
only the two new `benchmarks/` files. Nothing committed.

## Honest limits

- Test 6 shows the native importer is **not** a boundary control: pointed
  at a non-empty foreign deployment by an operator with shell access, it
  partially overwrites DB rows before crashing. The isolation boundary
  that held in tests 1-4/7 is deployment separation (credentials, DB,
  volumes, network), exactly as `isolation-architecture.md` prescribes.
- Test 8 shows the generic (non-offline) profile must not be described as
  egress-denied: only the offline profile (test 9) denies egress, and
  even there only at Compose-network level (no host firewall tested).
- Test 5 remains open by scope, not by failure.
- **Acceptance NOT met - keep #93 open**: the criterion "all nine
  observed to refuse" is not satisfied (test 5 NOT VERIFIED, test 6
  FAIL-observed, test 8 network FAIL on the generic profile). This
  evidence consolidates the partial result; it does not close #93.

## Residual addendum 2026-12-11 (#93, PR #127 follow-up; updated)

PR #127 (merged) already proved tests 1, 2, 3, 4, 7, 9 `PASS-refused` on
disposable deployments; that work is not repeated here. Operator
decisions recorded on issue #93 at 2026-12-11T11:38:15Z supersede the
"awaiting operator decision" framing of the original addendum
(`aeee5ee`, PR #166, already an ancestor of `origin/dev`): test 5
connector scope accepted, test 6 guard-as-control YES, test 8
profile-scoped YES. `benchmarks/isolation_residual_check.py` (offline,
synthetic/doc-level only, no network, no containers) guards that the
residual verdicts below still match the repo config/docs/evidence.
Exit 0 there means evidence consistency, **not** all-nine-refused.

| # | Residual verdict (2026-12-11, operator-scoped) | Basis / what is still missing |
|---|---|---|
| 5 | **NOT VERIFIED** (live-native path) | Connector-level evidence cited from backend PR #2 (other repo, not re-run here; identical vectors, cosine 1.0, never cross the personal/institutional boundary; predicate-only query surface). No embedder/pgvector exists in `stacks/paperless/`, so the live-native embedding-retrieval refusal was not observed and is never claimed as PASS. Operator decision 2026-12-11: connector scope accepted; live embedder + pgvector run remains scoped out |
| 6 | **PROVEN refused** (documented guard path) / **FAIL-observed** (native importer, direct shell) | Native importer (PR #127, retained as honest limit): pointed at a non-empty foreign deployment it partially overwrote DB rows before crashing `FileExistsError` - NOT a boundary control, and a shell operator can still bypass the guard and run it directly. Documented path: `stacks/paperless/restore_guard.py` (+ #92 guard, present in `dev`) refuses before the importer runs - exit 2 missing/ambiguous metadata, exit 3 cross-deployment, exit 4 non-empty target (also 5 restamp, 6 hash mismatch); measured in `benchmarks/backup-restore-evidence.md` second residuals: exit 3 cross-deployment with target count B=0, importer never invoked. Operator decision 2026-12-11: guard-as-control YES |
| 8 | **PASS-refused** (config + offline profile, profile-scoped) / **FAIL-observed** (generic-profile network) | No cloud provider env/config in the stack; `compose.offline.yaml` sets `internal: true` (see test 9), so the offline profile refuses egress. The generic profile's bridge network has egress open by design (README egress model; PR #127 measured HTTP 404 from `curl https://vision.googleapis.com/`), retained as FAIL-observed for that profile and never described as egress-denied. Operator decision 2026-12-11: profile-scoped YES |

**All-nine live-native refused is still NOT claimed - #93 stays OPEN.**
Under the operator-scoped criteria the residual verdicts above are
recorded and guarded offline; the live-native gaps remain explicitly
scoped out: test 5 `NOT VERIFIED` live-native, test 6 native importer
`FAIL-observed` on the direct-shell path (refused only on the
documented guard path), test 8 generic-profile network
`FAIL-observed` (refused only on the offline profile).
