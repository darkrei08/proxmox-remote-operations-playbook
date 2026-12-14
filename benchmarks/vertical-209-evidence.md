# STAB-07 #209 vertical evidence (disposable, 2026-12-12)

One-command disposable run: `python3 benchmarks/vertical_209_runner.py`
(homelab worktree) boots Paperless project `paperless-209` on
127.0.0.1:18009 + Postgres `pg-209` on 127.0.0.1:15509, runs the backend
test `test/integration/paperless-vertical-209.test.js`, tears down
(compose down, own volumes only). Exit 0.

Observed convergence timings (single live run, this host):

| Step | ms |
|---|---|
| ingest+ocr (native PDF upload to extracted text) | 13052 |
| reconcile-create | 462 |
| reconcile-metadata-update (no re-embed, embedCalls stayed 1) | 253 |
| reconcile-revoke | 142 |
| reconcile-delete | 134 |
| restart+reconcile (fresh PG store init) | 163 |

Proven live: create -> retrieval finds marker -> citation `active`;
metadata-only update keeps citation active with zero extra embed calls;
permission revocation (owner set, grants cleared) -> retrieval empty,
citation `access_revoked`; soft-delete -> retrieval stays empty;
restart from real PostgreSQL -> stale citation still fenced
(`access_revoked`/`deleted`), no resurrection.

Connector user must be a regular user with `view_document` bare
codename; superuser tokens bypass per-document grants (verified live).
`set_permissions` expects numeric user IDs.

Residuals (explicit, not hidden):
- After revoke, soft-delete keeps `access_revoked` (trash list has its
  own grants); engine does not transition revoked->deleted live.
- `archive_checksum` stays null via API v10 (#94); tuple uses checksum
  + text hash.
- Flush semantics: caller must `flush()`/`close()`; write-behind queues
  on microtask (documented in postgres-connector-store.js).
- Webhook live delivery: NOT RUN here (reconcile path used); offline
  convergence covered by backend WF-09 tests.
- Embedder is deterministic hashing (`hashing-fake-209`): no quality
  claims; actual-model evidence NOT RUN.

Offline regression: backend connector tests 32/32 PASS
(paperless + scheduler + postgres-connector-store fake-pool).
